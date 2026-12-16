"""KEYENCE WI-5000 の Ethernet 無手順通信（96M16364）。

接続設定は 8-2、エラー応答は 9-2、モード別の許可コマンドは 9-3 を参照。
connect と close は TCP 接続の管理、read_result は 6-6 の結果出力の受信を行う。
"""

import logging
import socket
from collections import deque
from decimal import Decimal
from math import isfinite
from time import monotonic
from typing import Any, Dict, List, Optional, Tuple, Union

from .wi5000_error import WI5000Error
from .wi5000_format import WI5000Format

try:
    from pycomm3 import CIPDriver
except ImportError:
    CIPDriver = None

__all__ = ["WI5000Driver", "WI5000Error"]


class WI5000Driver:
    """WI-5000 を一つの接続で逐次操作する。複数スレッドでの同時使用は不可。

    Args:
        host: コントローラーの IPv4 アドレス。
        port: 無手順通信ポート。
        local_ip: 送信元 IPv4 アドレス。None なら OS が選択する。
        timeout: 接続、送信、各応答の受信待ち時間（秒）。
        delimiter: コマンドと結果出力に共通の終端。CR または CR+LF。
        logger: XLogger または標準 logging 互換のロガー。
        log_level: ロガー未指定時の標準 logging のレベル。

    操作は正常応答まで待つ。通信異常時は切断し、自動再送しない。
    タイムアウト時は操作が実行済みの可能性がある。
    """

    def __init__(
        self,
        host: str = "192.168.10.20",
        port: int = 8500,
        *,
        local_ip: Optional[str] = None,
        timeout: float = 5.0,
        delimiter: bytes = b"\r",
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
    ):
        if delimiter not in (b"\r", b"\r\n"):
            raise ValueError("delimiter must be CR or CR+LF")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if logger is None:
            if log_level is None:
                log_level = "INFO"
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._address = (host, port)
        self._source = None
        if local_ip is not None:
            self._source = (local_ip, 0)
        self._timeout = timeout
        self._delimiter = delimiter
        self._socket: Optional[socket.socket] = None
        self._buffer = bytearray()
        self._results = deque()

    @property
    def connected(self) -> bool:
        """制御用ソケットを保持しているかを返す。相手の生存確認は行わない。"""
        return self._socket is not None

    def connect(self) -> None:
        """TCP 接続する。新しい接続では以前の未取得結果を破棄する。"""
        self._logger.info(
            f"== WI5000Driver.connect(address={self._address}, source={self._source})"
        )
        if self._socket is not None:
            raise RuntimeError("Already connected")
        try:
            self._socket = socket.create_connection(
                self._address,
                timeout=self._timeout,
                source_address=self._source,
            )
        except OSError as exc:
            self._logger.error(f"WI5000Driver.connect failed: {exc}")
            raise
        self._buffer.clear()
        self._results.clear()
        self._logger.info(f"Connected from {self._socket.getsockname()}")

    def close(self) -> None:
        """通信を終了する。機器のモードは変更しない。"""
        self._logger.info("== WI5000Driver.close()")
        if self._socket is not None:
            sock = self._socket
            self._socket = None
            sock.close()

    def _receive(self, deadline: float) -> bytes:
        sock = self._socket
        if sock is None:
            raise RuntimeError("Call connect() first")
        while True:
            # TCP の受信単位と行境界は一致しない。終端までを1行とし、後続のバイトは残す。
            end = self._buffer.find(self._delimiter)
            if end >= 0:
                line = bytes(self._buffer[:end])
                del self._buffer[: end + len(self._delimiter)]
                return line
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise socket.timeout("WI-5000 response timeout")
            sock.settimeout(remaining)
            chunk = sock.recv(8192)
            if not chunk:
                raise ConnectionError("WI-5000 closed the connection")
            self._buffer.extend(chunk)

    def _command(self, request: str, count: int = 0) -> Tuple[str, ...]:
        command = request.split(",")[0].encode("ascii")
        sock = self._socket
        if sock is None:
            raise RuntimeError("Call connect() first")
        try:
            sock.settimeout(self._timeout)
            self._logger.debug(f"WI5000Driver._command send {command.decode()}")
            sock.sendall(request.encode("ascii") + self._delimiter)
            # 測定行が応答より先に届いても、コマンドの待ち時間は送信時から数える。
            deadline = monotonic() + self._timeout
            while True:
                line = self._receive(deadline)
                if line.startswith(b"ER," + command + b","):
                    raise WI5000Error(command.decode(), line.split(b",", 2)[2].decode())
                if line.partition(b",")[0] == command:
                    fields = line.decode("ascii").split(",")[1:]
                    if len(fields) != count:
                        raise ValueError(f"Unexpected response: {line!r}")
                    self._logger.debug(
                        f"WI5000Driver._command received {command.decode()}"
                    )
                    return tuple(fields)
                # コマンド応答と一致しない行は受信順に保管する。
                self._results.append(line)
        except WI5000Error as exc:
            self._logger.error(f"WI5000Driver._command failed: {exc}")
            raise
        except (OSError, ValueError) as exc:
            self._logger.error(
                f"WI5000Driver._command {command.decode()} failed: {exc}"
            )
            self.close()
            raise

    def read_result(self, timeout: Optional[float] = None) -> bytes:
        """Ethernet（無手順）の受信行を終端を除くバイト列で返す（6-6）。

        timeout は受信待ち秒数。省略時は接続時の指定を使う。
        コマンドは送信しない。保管済みの行があれば古い順に返す。
        直前のトリガーとの対応や測定完了は判定しない。
        本体で出力項目を設定する必要があり、初期設定では何も出力されない。
        """
        self._logger.debug("== WI5000Driver.read_result()")
        if timeout is None:
            timeout = self._timeout
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if self._results:
            return self._results.popleft()
        try:
            return self._receive(monotonic() + timeout)
        except OSError as exc:
            self._logger.error(f"Read result failed: {exc}")
            self.close()
            raise

    def get_buffered_measurement_lines(
        self,
        finish_by: Optional[float] = None,
    ) -> List[str]:
        """受信済みの行を返す。単調時計の期限を指定した場合だけ途中の行も終端まで待つ。"""
        self._logger.debug("== WI5000Driver.get_buffered_measurement_lines()")
        sock = self._socket
        if sock is None:
            raise RuntimeError("Call connect() first")
        previous = sock.gettimeout()
        deadline = monotonic() + self._timeout
        try:
            # 出力の有無が不明でも、今読める分を回収したら元のタイムアウトに戻す。
            sock.setblocking(False)
            while True:
                try:
                    chunk = sock.recv(65536)
                except BlockingIOError:
                    break
                if not chunk:
                    if self._results or self._delimiter in self._buffer:
                        break
                    raise ConnectionError("WI-5000 closed the connection")
                self._buffer.extend(chunk)
                if monotonic() >= deadline:
                    raise TimeoutError("Continuous data on command connection")
        finally:
            sock.settimeout(previous)
        while self._delimiter in self._buffer:
            self._results.append(self._receive(monotonic()))
        lines = [line.decode("cp932", errors="replace") for line in self._results]
        self._results.clear()
        # 受信途中の行だけを期限まで補う。行の先頭すら届いていなければ待たない。
        if finish_by is not None and self._buffer:
            remaining = finish_by - monotonic()
            if remaining <= 0:
                raise TimeoutError("Incomplete Ethernet result")
            lines.append(self.read_result_text(timeout=remaining))
        return lines

    def buffer_measurement(self, timeout: float) -> None:
        """画像転送中に測定行を終端まで取り込み、画像との照合用に保持する。"""
        self._logger.debug("== WI5000Driver.buffer_measurement()")
        if self._results:
            return
        try:
            self._results.append(self.read_result(timeout))
        except (TimeoutError, socket.timeout) as exc:
            raise TimeoutError(
                f"No complete Ethernet measurement line, "
                f"incomplete bytes={len(self._buffer)}, delimiter={self._delimiter!r}"
            ) from exc

    def get_measurement_data(
        self,
        layout: WI5000Format,
        number: int,
        deadline: float,
    ) -> Tuple[str, Dict[str, Any], List[str]]:
        """同じ測定の無手順出力を取得し、原文、項目別の値、別回の行を返す。"""
        self._logger.info(f"== WI5000Driver.get_measurement_data(number={number})")
        other = []
        while True:
            # 完全な行を先に照合し、今回の行がなければ残り時間で続きを受信する。
            lines = self.get_buffered_measurement_lines()
            if not lines:
                self._logger.info(
                    f"Ethernet measurement {number}: waiting for delimiter "
                    f"{self._delimiter!r}, buffered bytes={len(self._buffer)}, "
                    f"other lines={len(other)}"
                )
                remaining = deadline - monotonic()
                try:
                    if remaining <= 0:
                        raise TimeoutError("Measurement deadline reached")
                    lines.append(self.read_result_text(timeout=remaining))
                except (TimeoutError, socket.timeout) as exc:
                    # 切断後も次の接続までは未終端の受信データが残っている。
                    raise TimeoutError(
                        f"other lines={len(other)}, incomplete bytes={len(self._buffer)}, "
                        f"expected delimiter={self._delimiter!r}"
                    ) from exc
            matches = []
            for line in lines:
                values = layout.parse(line, number)
                if values is None:
                    other.append(line)
                else:
                    matches.append((line, values))
            # 測定番号の列がない場合もあるため、候補が複数なら到着順で決めない。
            if len(matches) > 1:
                raise ValueError("Ambiguous Ethernet results for one trigger")
            if matches:
                line, values = matches[0]
                return line, values, other

    def get_controller_time(self) -> str:
        """TR で本体の時計を YY-MM-DD HH:MM:SS として返す（9-20）。"""
        self._logger.info("== WI5000Driver.get_controller_time()")
        fields = self._command("TR", 6)
        if not all(field.isdecimal() and len(field) <= 2 for field in fields):
            raise ValueError(f"Unexpected TR response: {fields}")
        yy, mo, dd, hh, mi, ss = (field.zfill(2) for field in fields)
        return f"{yy}-{mo}-{dd} {hh}:{mi}:{ss}"

    def read_result_text(
        self,
        timeout: Optional[float] = None,
        encoding: str = "cp932",
    ) -> str:
        """結果を1行読み、区切りや符号を保った文字列で返す（6-6）。"""
        self._logger.debug("== WI5000Driver.read_result_text()")
        return self.read_result(timeout).decode(encoding)

    def get_measurement_record(
        self,
        expected_number: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> Tuple[int, str]:
        """WI が自動出力する測定テキスト1行を、測定番号と全文の組で返す（6-6）。

        未着なら指定秒数まで待つ。本体の処理終了や画像保存の確認は行わない。

        本体の Ethernet 出力を「測定回数,測定値,…」の順に設定する。
        expected_number 省略時は次の結果を受け取る。指定時は番号の不一致を
        エラーにする。行は消費するので read_result を重ねて呼ぶ必要はない。
        """
        self._logger.info(
            f"== WI5000Driver.get_measurement_record(expected_number={expected_number})"
        )
        text = self.read_result_text(timeout)
        number_text, separator, values = text.partition(",")
        if not separator or not values.strip(", "):
            raise ValueError(f"Expected measurement number and values: {text!r}")
        if (
            len(number_text) != 10
            or not number_text.isascii()
            or not number_text.isdecimal()
        ):
            raise ValueError(f"Expected a 10-digit measurement number: {text!r}")
        number = int(number_text)
        if expected_number is not None and number != expected_number:
            raise ValueError(
                f"Expected measurement {expected_number}, received {number}",
            )
        self._logger.info(f"Received result for measurement {number}")
        return number, text

    def echo(self, text: str = "WI5000") -> str:
        """EC で半角英数字 1～128 文字の往復を確認し、返信文字列を返す（9-17）。"""
        self._logger.info("== WI5000Driver.echo() [EC]")
        if not text.isascii() or not text.isalnum() or len(text) > 128:
            raise ValueError("Expected 1 to 128 ASCII letters or digits")
        (reply,) = self._command(f"EC,{text}", 1)
        if reply != text:
            raise ValueError(f"Echo mismatch: {reply!r}")
        return reply

    def get_mode(self) -> int:
        """RM で設定モード（0）または運転モード（1）を返す（9-6）。"""
        self._logger.debug("== WI5000Driver.get_mode() [RM]")
        return self._read_flag("RM")

    def is_maintenance_running(self) -> bool:
        """RMS でメンテナンス実行中か確認する（9-9）。"""
        self._logger.debug("== WI5000Driver.is_maintenance_running() [RMS]")
        return bool(self._read_flag("RMS"))

    def _read_flag(self, command: str) -> int:
        (value,) = self._command(command, 1)
        if value not in ("0", "1"):
            raise ValueError(f"Unexpected {command} value: {value!r}")
        return int(value)

    def get_program(self) -> Tuple[int, int]:
        """運転中に PR で SD カード番号と検査設定番号を返す（9-7）。"""
        self._logger.debug("== WI5000Driver.get_program() [PR]")
        card, number = self._command("PR", 2)
        if not card.isdecimal() or not number.isdecimal():
            raise ValueError(f"Unexpected response: PR,{card},{number}")
        if int(card) not in (1, 2) or int(number) > 999:
            raise ValueError(f"Unexpected response: PR,{card},{number}")
        return int(card), int(number)

    def set_program(self, card: int, number: int) -> None:
        """運転中に PW で検査設定を切り換える（9-7）。

        未保存の変更は破棄され、切り換え成功時に環境設定が保存される。
        """
        self._logger.info(
            f"== WI5000Driver.set_program(card={card}, number={number}) [PW]"
        )
        if type(card) is not int or card not in (1, 2):
            raise ValueError("SD card must be 1 or 2")
        if type(number) is not int or not 0 <= number <= 999:
            raise ValueError("Program must be 0 to 999")
        self._command(f"PW,{card},{number:03d}")

    def run_mode(self) -> None:
        """R0 で運転へ移行する。内部トリガーでは反復撮像が始まる（3-4、9-4）。"""
        self._logger.info("== WI5000Driver.run_mode() [R0]")
        self._command("R0")

    def setup_mode(self) -> None:
        """S0 で設定モードに移行する。未出力の結果は失われ得る（3-4、9-5）。"""
        self._logger.info("== WI5000Driver.setup_mode() [S0]")
        self._command("S0")

    def get_execution_condition(self) -> int:
        """運転中に EXR で有効な実行条件番号（0～99）を読む（9-11）。"""
        self._logger.debug("== WI5000Driver.get_execution_condition() [EXR]")
        (value,) = self._command("EXR", 1)
        if not value.isdecimal() or int(value) > 99:
            raise ValueError(f"Unexpected response: EXR,{value}")
        return int(value)

    def set_execution_condition(self, number: int) -> None:
        """運転中に EXW で既存の実行条件番号を選ぶ（6-18、9-10）。"""
        self._logger.info(
            f"== WI5000Driver.set_execution_condition(number={number}) [EXW]"
        )
        if type(number) is not int or not 0 <= number <= 99:
            raise ValueError("Execution condition must be 0 to 99")
        self._command(f"EXW,{number}")

    def set_trigger_delay(
        self,
        delay_ms: int,
        capture: Optional[int] = None,
    ) -> None:
        """運転中に CTD で撮像開始までの遅延を設定する（3-4、3-5、9-8）。

        Args:
            delay_ms: トリガーから撮像までの遅延（0～999 ms）。
            capture: 複数回撮像時のみ必須。1 から設定撮像回数（最大 8）まで。
        """
        self._logger.info(
            f"== WI5000Driver.set_trigger_delay(delay_ms={delay_ms}, capture={capture}) [CTD]"
        )
        if type(delay_ms) is not int or not 0 <= delay_ms <= 999:
            raise ValueError("Delay must be 0 to 999 ms")
        request = f"CTD,{delay_ms:03d}"
        if capture is not None:
            if type(capture) is not int or not 1 <= capture <= 8:
                raise ValueError("Capture must be 1 to 8")
            request += f",{capture}"
        self._command(request)

    @staticmethod
    def _validate_judgment_item(tool: int, item: int) -> None:
        if type(tool) is not int or not 0 <= tool <= 999:
            raise ValueError("Expected a three-digit tool number")
        # プロファイル測定の項目 ID は測定番号を含み、4桁を超える（9-11）。
        if type(item) is not int or item < 0:
            raise ValueError("Invalid judgment item ID")

    def get_judgment_limits(self, tool: int, item: int) -> Tuple[float, float]:
        """DR で指定ツールの判定下限、上限を本体の単位で返す（9-12）。"""
        self._logger.info(
            f"== WI5000Driver.get_judgment_limits(tool={tool}, item={item})"
        )
        self._validate_judgment_item(tool, item)
        prefix = f"DR,{tool:03d},{item:04d}"
        (low,) = self._command(f"{prefix},1", 1)
        (high,) = self._command(f"{prefix},0", 1)
        lower, upper = float(low), float(high)
        if not isfinite(lower) or not isfinite(upper) or lower > upper:
            raise ValueError(f"Invalid judgment limits: {low}, {high}")
        return lower, upper

    @classmethod
    def validate_judgment_limits(
        cls,
        tool: int,
        item: int,
        lower: float,
        upper: float,
    ) -> None:
        """本体への送信前に判定対象と公差の形式を確認する。"""
        cls._validate_judgment_item(tool, item)
        for value in (lower, upper):
            if type(value) not in (int, float) or not isfinite(value):
                raise ValueError("Expected finite judgment limits")
        if lower > upper:
            raise ValueError("Lower limit exceeds upper limit")

    def set_judgment_limits(
        self,
        tool: int,
        item: int,
        lower: float,
        upper: float,
    ) -> None:
        """DW で公差を変更し、DR で照合する（9-11～9-12）。途中失敗時は復元しない。"""
        self._logger.info(
            f"== WI5000Driver.set_judgment_limits(tool={tool}, item={item}, lower={lower}, upper={upper})"
        )
        self.validate_judgment_limits(tool, item, lower, upper)
        old_lower, old_upper = self.get_judgment_limits(tool, item)
        if (lower, upper) == (old_lower, old_upper):
            return
        # 新しい下限が旧上限を超えるときは、先に上限を広げる。
        changes = [(1, lower, old_lower), (0, upper, old_upper)]
        if lower > old_upper:
            changes.reverse()
        for side, value, old in changes:
            if value != old:
                self._command(
                    f"DW,{tool:03d},{item:04d},{side},{Decimal(str(value)):f}"
                )
        if self.get_judgment_limits(tool, item) != (lower, upper):
            raise ValueError(f"Judgment limits mismatch: tool={tool}, item={item}")

    def get_measurement_status(self, cip: Optional[Any] = None) -> Dict[str, bool]:
        """EtherNet/IP の入力 Assembly 100 属性 3 を読み取る（9-72、9-74）。

        Args:
            cip: 接続済みの CIPDriver。省略時だけこの照会で接続・切断する。

        Returns:
            9-72 の割付に従う信号の瞬時値。exposure_busy は撮像中、
            busy は測定処理またはコマンド処理中。ready はトリガー受付可。
            run は運転モード。各信号の OFF だけでは測定完了を判定できない。
        """
        self._logger.debug("== WI5000Driver.get_measurement_status()")
        if cip is not None:
            return self._get_measurement_status_read(cip)
        if CIPDriver is None:
            raise RuntimeError(
                "状態不明。EtherNet/IP の読取りには pycomm3 が必要です。"
            )
        # 無手順の制御ソケットとは別に、この照会で開いた EtherNet/IP 接続だけを閉じる。
        connection = CIPDriver(self._address[0])
        try:
            if not connection.open():
                raise ConnectionError("状態不明。EtherNet/IP に接続できません。")
            return self._get_measurement_status_read(connection)
        finally:
            connection.close()

    def _get_measurement_status_read(self, cip: Any) -> Dict[str, bool]:
        self._logger.debug("Reading EtherNet/IP input assembly 100")
        response = cip.generic_message(
            service=b"\x0e",
            class_code=b"\x04",
            instance=100,
            attribute=3,
            connected=False,
            route_path=False,
        )
        if response.error:
            self._logger.error(f"EtherNet/IP read failed: {response.error}")
            raise RuntimeError(f"EtherNet/IP read failed: {response.error}")
        data = response.value
        if not isinstance(data, (bytes, bytearray)) or len(data) < 4:
            raise ValueError("Invalid EtherNet/IP input assembly")
        return {
            "ready": bool(data[1] & 0x01),
            "run": bool(data[3] & 0x01),
            "busy": bool(data[3] & 0x02),
            "exposure_busy": bool(data[3] & 0x04),
        }

    def has_pending_data(self) -> bool:
        """受信バッファーに未取得の結果行または受信途中のデータがあるか返す。"""
        self._logger.debug("== WI5000Driver.has_pending_data()")
        return bool(self._results or self._buffer)

    def trigger(self) -> None:
        """外部トリガーの Ethernet 入力で撮像を開始する（3-4、3-5、9-4）。

        TG は引数なし。通常撮像なら 1 回で 1 測定、複数回撮像なら 1 撮像分。
        受付応答まで待つ。測定結果は read_result() で別途受信する。
        """
        self._logger.info("== WI5000Driver.trigger() [TG]")
        self._command("TG")

    def set_trigger_enabled(self, enabled: bool) -> None:
        """TE で次のトリガーを許可または禁止する（3-4、9-14）。

        False で全トリガー入力を停止し、READY が OFF になる。受付済みの
        測定は取り消さず、結果出力は継続する。True で入力を再許可する。
        """
        self._logger.info(
            f"== WI5000Driver.set_trigger_enabled(enabled={enabled}) [TE]"
        )
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be bool")
        self._command(f"TE,{int(enabled)}")

    def set_output_enabled(self, enabled: bool) -> None:
        """運転中に OE で結果・画像の出力を一括制御する（96M16364、9-14）。

        False は出力バッファーをクリアし、端子出力にも影響する。
        True は次回トリガーから結果出力を再開する。出力項目や転送先は変更しない。
        """
        self._logger.info(f"== WI5000Driver.set_output_enabled(enabled={enabled}) [OE]")
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be bool")
        self._command(f"OE,{int(enabled)}")

    def export_history_images(
        self,
        measurement_number: Union[int, str] = "NW",
        *,
        ng_only: bool = False,
        usb_hdd: bool = False,
    ) -> None:
        """運転中に HS で本体履歴を外部媒体へ書き出す（96M16364、9-16）。

        Args:
            measurement_number: 測定番号、最新の "NW"、または全件の "AL"。
            ng_only: True で総合 NG 履歴を選択する。
            usb_hdd: False は SD2、True は USB HDD に書き出す。

        本体の wi/hist/検査設定番号/年月日_時分秒 に同名ファイルがあれば
        上書きする。FTP 送信や PC への保存は行わない。
        """
        self._logger.info(
            f"== WI5000Driver.export_history_images(measurement_number={measurement_number!r}) [HS]"
        )
        if type(measurement_number) is int:
            if not 1 <= measurement_number <= 1_000_000_000:
                raise ValueError("Measurement number out of range")
        elif measurement_number not in ("NW", "AL"):
            raise ValueError("Expected a measurement number, NW or AL")
        if not isinstance(ng_only, bool) or not isinstance(usb_hdd, bool):
            raise TypeError("ng_only and usb_hdd must be bool")
        self._command(f"HS,{int(ng_only)},{measurement_number},{int(usb_hdd)}")

    def clear_error(self) -> None:
        """CE でエラー状態を解除する（9-6）。"""
        self._logger.info("== WI5000Driver.clear_error() [CE]")
        self._command("CE")

    def save_settings(self) -> None:
        """運転中に SS で現在の検査設定と環境設定を保存する（9-5）。"""
        self._logger.info("== WI5000Driver.save_settings() [SS]")
        self._command("SS")
