"""WI-5000 の測定操作と FTP 転送を組み合わせる利用者向け API。"""

import json
import logging
import re
import socket
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
from math import isfinite
from pathlib import Path, PurePosixPath
from threading import RLock
from time import monotonic, sleep
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import numpy as np
    from PIL import Image
except ImportError:
    Image = None

if __name__ == "__main__" and __spec__ is None:
    # ファイルを直接実行した場合も、このリポジトリの src を参照する。
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wi5000.config import Config
from wi5000.wi5000_driver import WI5000Driver
from wi5000.wi5000_error import WI5000Error
from wi5000.wi5000_ftp_client import WI5000FTPClient
from wi5000.wi5000_ftp_server import WI5000FTPServer
from wi5000.wi5000_format import WI5000Format

_Limits = List[Tuple[int, int, float, float]]

__all__ = ["WI5000Ctrl", "WI5000Error"]


class WI5000Ctrl:
    """無手順通信の全操作に加え、同じ本体の FTP 取得と受信を管理する。

    無手順通信は最初の操作で接続し、close() まで再利用する。
    通信断で失敗した操作は再送せず、次の操作で接続を開き直す。
    config 指定時はその設定一式を優先し、省略時だけ直接引数を使う。
    wi_ip は WI 本体、receiver_ip は制御接続の送信元と画像受信に使う PC の IP。
    ftp_port は本体側の FTP ポート、ftp_encoding は FTP ファイル名の文字コード。
    receiver_user、receiver_password、receiver_port は meas で使用する
    PC 側の受信設定。WI の送信先に合わせる。空パスワードは隔離 LAN 専用。
    format_file は WI の出力設定に合わせた JSON のパス。未指定時は無手順の1行を待つ。
    """

    SETUP_MODE = "SETUP_MODE"
    RUN_MODE = "RUN_MODE"

    def __init__(
        self,
        wi_ip: Optional[str] = None,
        port: Optional[int] = None,
        *,
        receiver_ip: Optional[str] = None,
        timeout: Optional[float] = None,
        delimiter: Optional[bytes] = None,
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
        ftp_port: Optional[int] = None,
        ftp_encoding: Optional[str] = None,
        receiver_user: Optional[str] = None,
        receiver_password: Optional[str] = None,
        receiver_port: Optional[int] = None,
        format_file: Optional[Union[str, Path]] = None,
        config: Optional[Config] = None,
    ):
        if config is not None:
            wi_ip = config.WI_IP
            port = config.WI_PORT
            timeout = config.WI_TIMEOUT
            ftp_port = config.FTP_PORT
            receiver_ip = config.RECEIVER_IP
            receiver_port = config.RECEIVER_PORT
            receiver_user = config.RECEIVER_USER
            receiver_password = config.RECEIVER_PASSWORD
            format_file = config.FORMAT_FILE
            log_level = config.LOGGER_LEVEL
            ftp_encoding = config.FTP_ENCODING
            delimiter = config.delimiter
        else:
            if wi_ip is None:
                wi_ip = Config.WI_IP
            if port is None:
                port = Config.WI_PORT
            if timeout is None:
                timeout = Config.WI_TIMEOUT
            if delimiter is None:
                delimiter = Config().delimiter
            if ftp_encoding is None:
                ftp_encoding = Config.FTP_ENCODING
            if ftp_port is None:
                ftp_port = Config.FTP_PORT
            if receiver_ip is None:
                receiver_ip = Config.RECEIVER_IP
            if receiver_port is None:
                receiver_port = Config.RECEIVER_PORT
            if receiver_user is None:
                receiver_user = Config.RECEIVER_USER
            if receiver_password is None:
                receiver_password = Config.RECEIVER_PASSWORD
            if format_file is None:
                format_file = Config.FORMAT_FILE
            if log_level is None:
                log_level = Config.LOGGER_LEVEL
        if logger is None:
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._log_level = log_level
        self._timeout = timeout
        # 複合操作の途中に別の要求が割り込んで応答や測定行を消費しないようにする。
        self._control_lock = RLock()
        self._waiting_for_result = False
        self._last_status_signals = None
        self._driver = WI5000Driver(
            wi_ip,
            port,
            local_ip=receiver_ip,
            timeout=timeout,
            delimiter=delimiter,
            logger=self._logger,
            log_level=self._log_level,
        )
        self._host = wi_ip
        self._local_ip = receiver_ip
        self._ftp_encoding = ftp_encoding
        self._receiver_user = receiver_user
        self._receiver_password = receiver_password
        self._receiver_port = receiver_port
        self._format_file = format_file
        self._last_measurement = None
        self._result_source = None
        self._default_program = None
        self._default_condition = None
        self._default_delay_ms = None
        self._default_limits = None
        self._ftp_client = WI5000FTPClient(
            wi_ip,
            ftp_port,
            local_ip=receiver_ip,
            timeout=timeout,
            encoding=ftp_encoding,
            logger=self._logger,
            log_level=self._log_level,
        )
        self._ftp_server: Optional[WI5000FTPServer] = None

    def set_result_source(self, source: str) -> None:
        """測定値に採用する経路を指定する。WI の出力設定は変更しない。"""
        self._logger.info(f"== WI5000Ctrl.set_result_source(source={source})")
        if source not in ("ethernet", "ftp"):
            raise ValueError("result source must be ethernet or ftp")
        self._result_source = source

    def connect(self) -> None:
        """制御接続を先に開く。接続済みなら未取得の結果を保持したまま再利用する。"""
        with self._control_lock:
            if self._driver.connected:
                return
            self._logger.info("== WI5000Ctrl.connect()")
            self._driver.connect()

    @contextmanager
    def _control_session(self):
        """無手順通信の接続確認から応答の取得までを直列化する。"""
        with self._control_lock:
            self.connect()
            yield

    def read_result(self, timeout: Optional[float] = None) -> bytes:
        """Ethernet（無手順）の受信行を終端を除くバイト列で返す（6-6）。

        timeout は受信待ち秒数。省略時は接続時の指定を使う。
        コマンドは送信しない。保管済みの行があれば古い順に返す。
        直前のトリガーとの対応や測定完了は判定しない。
        本体で出力項目を設定する必要があり、初期設定では何も出力されない。
        """
        self._logger.debug("== WI5000Ctrl.read_result()")
        with self._control_session():
            return self._driver.read_result(timeout)

    def get_buffered_measurement_lines(self) -> List[str]:
        """WI の測定テキストから、受信済みの完全な行を取り出す。

        測定番号・ツール測定値・判定値などの列は本体の出力設定に従う。
        新たな送信を要求せず、未着なら空リストを返す。取得済みの行は消費する。
        """
        self._logger.debug("== WI5000Ctrl.get_buffered_measurement_lines()")
        with self._control_session():
            try:
                return self._driver.get_buffered_measurement_lines()
            except OSError:
                self._driver.close()
                raise

    def read_result_text(
        self,
        timeout: Optional[float] = None,
        encoding: str = "cp932",
    ) -> str:
        """結果を1行読み、区切りや符号を保った文字列で返す（6-6）。"""
        self._logger.debug("== WI5000Ctrl.read_result_text()")
        with self._control_session():
            return self._driver.read_result_text(timeout, encoding)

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
            f"== WI5000Ctrl.get_measurement_record(expected_number={expected_number})"
        )
        with self._control_session():
            return self._driver.get_measurement_record(expected_number, timeout)

    def echo(self, text: str = "WI5000") -> str:
        """EC で半角英数字 1～128 文字の往復を確認し、返信文字列を返す（9-17）。"""
        self._logger.info("== WI5000Ctrl.echo()")
        with self._control_session():
            return self._driver.echo(text)

    def get_mode(self) -> str:
        """RM で読み取った本体のモードを SETUP_MODE または RUN_MODE で返す（9-6）。"""
        self._logger.debug("== WI5000Ctrl.get_mode()")
        with self._control_session():
            if self._driver.get_mode() == 0:
                return self.SETUP_MODE
            return self.RUN_MODE

    def set_mode(self, mode: str) -> None:
        """本体を RUN_MODE（運転モード）か SETUP_MODE（設定モード）に切り替える。

        定数または同じ綴りの文字列 "RUN_MODE"、"SETUP_MODE" を指定する。
        内部トリガーでは運転移行で撮像が始まる。設定移行前に出力完了を確認する。
        """
        self._logger.info(f"== WI5000Ctrl.set_mode(mode={mode})")
        if mode == self.RUN_MODE:
            self.run_mode()
        elif mode == self.SETUP_MODE:
            self.setup_mode()
        else:
            raise ValueError(f"RUN_MODE または SETUP_MODE を指定してください: {mode!r}")

    def get_controller_time(self) -> str:
        """TR で本体の時計を YY-MM-DD HH:MM:SS として返す（9-20）。"""
        self._logger.info("== WI5000Ctrl.get_controller_time()")
        with self._control_session():
            return self._driver.get_controller_time()

    def is_maintenance_running(self) -> bool:
        """RMS でメンテナンス実行中か確認する（9-9）。"""
        self._logger.debug("== WI5000Ctrl.is_maintenance_running()")
        with self._control_session():
            return self._driver.is_maintenance_running()

    def get_program(self) -> Tuple[int, int]:
        """運転中に PR で SD カード番号と検査設定番号を返す（9-7）。"""
        self._logger.debug("== WI5000Ctrl.get_program()")
        with self._control_session():
            return self._driver.get_program()

    def set_program(self, card: int, number: int) -> None:
        """運転中に PW で検査設定を切り換える（9-7）。

        未保存の変更は破棄され、切り換え成功時に環境設定が保存される。
        """
        self._logger.info(f"== WI5000Ctrl.set_program(card={card}, number={number})")
        with self._control_session():
            self._driver.set_program(card, number)

    def run_mode(self) -> None:
        """R0 で運転へ移行する。内部トリガーでは反復撮像が始まる（3-4、9-4）。"""
        self._logger.info("== WI5000Ctrl.run_mode()")
        with self._control_session():
            self._driver.run_mode()

    def setup_mode(self) -> None:
        """S0 で設定モードに移行する。未出力の結果は失われ得る（3-4、9-5）。"""
        self._logger.info("== WI5000Ctrl.setup_mode()")
        with self._control_session():
            self._driver.setup_mode()

    def get_execution_condition(self) -> int:
        """運転中に EXR で有効な実行条件番号（0～99）を読む（9-11）。"""
        self._logger.debug("== WI5000Ctrl.get_execution_condition()")
        with self._control_session():
            return self._driver.get_execution_condition()

    def set_execution_condition(self, number: int) -> None:
        """運転中に EXW で既存の実行条件番号を選ぶ（6-18、9-10）。"""
        self._logger.info(f"== WI5000Ctrl.set_execution_condition(number={number})")
        with self._control_session():
            self._driver.set_execution_condition(number)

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
            f"== WI5000Ctrl.set_trigger_delay(delay_ms={delay_ms}, capture={capture})"
        )
        with self._control_session():
            self._driver.set_trigger_delay(delay_ms, capture)

    def is_busy(self, cip: Optional[Any] = None) -> bool:
        """同じインスタンスの meas() が TG 受付後に結果を待っている間は True。

        Ethernet 出力時は最初の完全な測定行の受信まで、FTP のみなら結果の
        取得までを示す。失敗時も待機を解除する。画像保存の完了や合否は
        meas() の戻り値で確認する。単独の trigger() は追跡しない。
        cip=True または接続済み CIPDriver を指定すると、本体の信号を照会する。
        """
        if cip is None:
            # 測定中も別スレッドから照会できるよう、制御用ロックを取らずに読む。
            busy = self._waiting_for_result
            self._logger.debug(f"== WI5000Ctrl.is_busy() waiting for result={busy}")
            return busy
        self._logger.debug("== WI5000Ctrl.is_busy() via EtherNet/IP")
        status = self.get_measurement_status(cip)
        return status["exposure_busy"] or status["busy"]

    def get_measurement_status(self, cip: Optional[Any] = None) -> Dict[str, Any]:
        """本体の瞬時状態と信号を返す。測定完了や画像到着は判定しない。

        cip を省略するか True を指定すると、この照会のために接続を開閉する。
        接続済みの CIPDriver を指定した場合は呼び出し側で閉じる。
        """
        self._logger.debug("== WI5000Ctrl.get_measurement_status()")
        if cip is True:
            cip = None
        try:
            status = self._driver.get_measurement_status(cip)
        except Exception as exc:
            self._logger.error(f"WI5000Ctrl.get_measurement_status failed: {exc}")
            raise
        if status["exposure_busy"]:
            state = "撮像中"
        elif status["busy"]:
            state = "処理中（測定処理またはコマンド処理）"
        elif status["run"]:
            state = "撮像・処理ともに非稼働"
        else:
            state = "運転モード外"
        signals = (status["run"], status["exposure_busy"], status["busy"])
        if signals != self._last_status_signals:
            self._last_status_signals = signals
            self._logger.info(
                f"WI5000Ctrl.get_measurement_status run={signals[0]}, "
                f"exposure_busy={signals[1]}, busy={signals[2]}",
            )
        return {"state": state, **status}

    def trigger(self) -> None:
        """外部トリガーの Ethernet 入力で撮像を開始する（3-4、3-5、9-4）。"""
        self._logger.info("== WI5000Ctrl.trigger()")
        with self._control_session():
            self._driver.trigger()

    def set_trigger_enabled(self, enabled: bool) -> None:
        """TE で次のトリガーを許可または禁止する（3-4、9-14）。

        False で全トリガー入力を停止し、READY が OFF になる。受付済みの
        測定は取り消さず、結果出力は継続する。True で入力を再許可する。
        """
        self._logger.info(f"== WI5000Ctrl.set_trigger_enabled(enabled={enabled})")
        with self._control_session():
            self._driver.set_trigger_enabled(enabled)

    def set_all_measurement_outputs_enabled(self, enabled: bool) -> None:
        """画像出力と同時に測定結果・端子出力も切り替える（OE、96M16364、9-14）。

        運転中に使用する。画像だけを個別に切り替えることはできない。
        False は出力バッファーをクリアし、端子出力にも影響する。
        True は次回トリガーから結果出力を再開する。出力項目や転送先は変更しない。
        """
        self._logger.info(
            f"== WI5000Ctrl.set_all_measurement_outputs_enabled(enabled={enabled})"
        )
        with self._control_session():
            self._driver.set_output_enabled(enabled)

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
        self._logger.info("== WI5000Ctrl.export_history_images()")
        with self._control_session():
            self._driver.export_history_images(
                measurement_number,
                ng_only=ng_only,
                usb_hdd=usb_hdd,
            )

    def clear_error(self) -> None:
        """CE でエラー状態を解除する（9-6）。"""
        self._logger.info("== WI5000Ctrl.clear_error()")
        with self._control_session():
            self._driver.clear_error()

    def save_settings(self) -> None:
        """運転中に SS で現在の検査設定と環境設定を保存する（9-5）。"""
        self._logger.info("== WI5000Ctrl.save_settings()")
        with self._control_session():
            self._driver.save_settings()

    def get_judgment_limits(self, tool: int, item: int) -> Tuple[float, float]:
        """運転中に指定ツールの項目の判定下限、上限を本体の単位で取得する。"""
        self._logger.info(
            f"== WI5000Ctrl.get_judgment_limits(tool={tool}, item={item})"
        )
        with self._control_session():
            return self._driver.get_judgment_limits(tool, item)

    def set_judgment_limits(
        self,
        tool: int,
        item: int,
        lower: float,
        upper: float,
    ) -> None:
        """運転中の本体に判定下限・上限を即時設定する。途中失敗時の復元は行わない。"""
        self._logger.info(
            f"== WI5000Ctrl.set_judgment_limits(tool={tool}, item={item}, lower={lower}, upper={upper})"
        )
        with self._control_session():
            self._driver.set_judgment_limits(tool, item, lower, upper)

    def set_meas_defaults(
        self,
        *,
        program: Optional[Tuple[int, int]] = None,
        condition: Optional[int] = None,
        delay_ms: Optional[int] = None,
        limits: Optional[_Limits] = None,
    ) -> None:
        """次回以降の meas の既定値一式を置き換える。通信せず、引数なしで全解除する。

        program は (SD番号, 検査設定番号)、limits は (ツール番号, 項目ID, 下限, 上限)
        のリスト。condition は実行条件番号、delay_ms は撮像遅延（ms）。
        """
        self._logger.info(
            f"== WI5000Ctrl.set_meas_defaults(program={program}, condition={condition}, delay_ms={delay_ms})"
        )
        self._validate_measurement_settings(condition, delay_ms, program, limits)
        self._default_program = program
        self._default_condition = condition
        self._default_delay_ms = delay_ms
        self._default_limits = None
        if limits is not None:
            self._default_limits = list(limits)

    @staticmethod
    def _validate_measurement_settings(
        condition: Optional[int],
        delay_ms: Optional[int],
        program: Optional[Tuple[int, int]] = None,
        limits: Optional[_Limits] = None,
    ) -> None:
        if program is not None:
            if not isinstance(program, tuple) or len(program) != 2:
                raise ValueError("Expected (SD card, program number)")
            card, number = program
            if type(card) is not int or card not in (1, 2):
                raise ValueError("SD card must be 1 or 2")
            if type(number) is not int or not 0 <= number <= 999:
                raise ValueError("Program must be 0 to 999")
        if limits is not None:
            if not isinstance(limits, list):
                raise ValueError("Expected a list of judgment limits")
            seen = set()
            for entry in limits:
                if not isinstance(entry, tuple) or len(entry) != 4:
                    raise ValueError("Expected (tool, item, lower, upper)")
                WI5000Driver.validate_judgment_limits(*entry)
                if entry[:2] in seen:
                    raise ValueError("Duplicate judgment item")
                seen.add(entry[:2])
        if condition is not None:
            if type(condition) is not int or not 0 <= condition <= 99:
                raise ValueError("Execution condition must be 0 to 99")
        if delay_ms is not None:
            if type(delay_ms) is not int or not 0 <= delay_ms <= 999:
                raise ValueError("Delay must be 0 to 999 ms")

    def configure_measurement(
        self,
        *,
        condition: Optional[int] = None,
        delay_ms: Optional[int] = None,
    ) -> Tuple[int, int, int]:
        """運転中に指定項目だけを設定し、SD番号・検査設定番号・実行条件番号を返す。

        condition は 0～99、delay_ms は通常撮像の遅延 0～999 ms。
        指定なしなら照会のみ。遅延は読戻し不可。途中失敗時の自動復元は行わない。
        """
        self._logger.info(
            f"== WI5000Ctrl.configure_measurement(condition={condition}, delay_ms={delay_ms})"
        )
        self._validate_measurement_settings(condition, delay_ms)
        with self._control_session():
            if self.get_mode() != self.RUN_MODE:
                raise RuntimeError("Run mode required for measurement settings")
            card, program = self.get_program()
            current = self.get_execution_condition()
            if condition is not None and current != condition:
                self.set_execution_condition(condition)
                current = self.get_execution_condition()
                if current != condition:
                    raise RuntimeError(f"Unexpected execution condition: {current}")
            if delay_ms is not None:
                self.set_trigger_delay(delay_ms)
            return card, program, current

    def start_measurement(self, cip: Optional[Any] = None) -> None:
        """通常撮像・外部 Ethernet トリガーで TG を1回送り、受付応答まで待つ。

        設定モードなら運転に移行する。内部トリガーでは使用しない。
        cip=True または接続済み CIPDriver を指定すると、測定直前の信号も確認する。
        入力禁止は自動解除しない。
        """
        self._logger.info("== WI5000Ctrl.start_measurement()")
        with self._control_session():
            if self.get_mode() == self.SETUP_MODE:
                self.set_mode(self.RUN_MODE)
                if self.get_mode() != self.RUN_MODE:
                    raise RuntimeError("Failed to enter run mode")
            if cip is not None:
                status = self.get_measurement_status(cip)
                if (
                    not status["run"]
                    or not status["ready"]
                    or status["busy"]
                    or status["exposure_busy"]
                ):
                    raise RuntimeError(f"Not ready to trigger: {status}")
            # 前回の未読行や行の断片があると、今回の結果として取り込むおそれがある。
            if self._driver.has_pending_data():
                raise RuntimeError("Unread data before trigger")
            self.trigger()

    def meas(
        self,
        save_dir: Union[str, Path],
        *,
        condition: Optional[int] = None,
        delay_ms: Optional[int] = None,
        program: Optional[Tuple[int, int]] = None,
        limits: Optional[_Limits] = None,
        timeout: float = 60.0,
        cip: Optional[Any] = None,
        remote_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """トリガーを1回送り、設定した画像と測定情報を同じ日時フォルダーに保存する。

        外部 Ethernet トリガー、自動命名、毎回出力で使用する。
        format.json の image_names は WI の自動命名で _IMG_ と _OK.bmp または
        _NG.bmp の間にある識別名を大文字で列挙する。既定は ["HEIGHT", "CONTRAST"]。
        撮像回が付く場合は HEIGHT_1 など数字まで合わせる。任意名・空リスト・重複は
        ValueError になる。リストの長さは待ち受ける枚数で、本体の撮像回数は変更しない。
        全画像と、enabled が真の各経路で測定テキスト1行が揃うまで待つ。
        同期実行する。別スレッドで実行する場合は WI5000ThreadCtrl に委譲する。
        fields が空でも受信は必要。識別できた測定番号は画像の番号と照合する。
        他の入力と滞留画像を除く。必要時は運転に移行し、設定を自動復元しない。
        失敗時も TG は再送しない。正常時は制御接続を維持し、受信異常時は切断する。

        Args:
            save_dir: 測定ごとに日時フォルダーを作成する親ディレクトリ。
            condition: 実行条件番号（0～99）。省略時は set_meas_defaults の値を使う。
            delay_ms: 撮像遅延（0～999 ms）。読戻し不可。
            program: (SD番号, 検査設定番号)。切替時は未保存の変更が失われる。
            limits: (ツール番号, 項目ID, 下限, 上限) のリスト。空リストなら変更しない。
            timeout: TG 受付後の測定テキスト、画像、状態に共通の待ち時間（秒）。
            cip: True または接続済み CIPDriver。指定時は測定前後の状態を確認する。
            remote_dir: SD2 から取得する場合の本体側の画像フォルダー。

        Returns:
            result は合格 True、不合格 False。判定不明や通信失敗は例外。
            fields は設定した名前に対応する文字列の辞書。日時の6列は連結する。
            採用した測定行の原文は result_lines に残す。列数、CSV、型の不一致時は
            parse_error に理由を残し、テキストの値を使わず画像名で合否を判定する。
            measurement_number は本体の測定番号、image_paths は画像名と保存先の辞書。
            measurements は設定した測定値、completion は完了の根拠を示す。
            画像だけを受信する設定では result_source は None になる。
            NumPy と Pillow があれば、同じ回の画像行列を get_last_measurement() で取得できる。
            有効な経路の結果を待つ。画像取得のみでは BUSY 解除を保証しない。
        """
        self._logger.info(f"== WI5000Ctrl.meas(save_dir={save_dir}, timeout={timeout})")
        if program is None:
            program = self._default_program
        if condition is None:
            condition = self._default_condition
        if delay_ms is None:
            delay_ms = self._default_delay_ms
        if limits is None:
            limits = self._default_limits
            # 同じツール番号でも検査設定が変わると判定対象が異なるため、既定の閾値を流用しない。
            if limits and program != self._default_program:
                raise ValueError("Specify limits or [] for a different program")
        self._validate_measurement_settings(condition, delay_ms, program, limits)
        if not isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be positive and finite")
        if self._ftp_server is not None:
            raise RuntimeError("FTP receiver already active")
        try:
            # 測定途中で format.json が編集されても、受信と保存には開始時の定義を使う。
            config, layouts = self._meas_config()
        except Exception as exc:
            self._logger.error(f"WI5000Ctrl.meas failed ({type(exc).__name__}): {exc}")
            raise
        if remote_dir is not None and config["ftp"]["enabled"]:
            raise ValueError("FTP results require direct image transfer")
        directory = Path(save_dir).resolve() / datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )
        directory.mkdir(parents=True)
        log = directory / "run.log"
        log.write_text("Preparing measurement\n", encoding="utf-8")
        self._logger.info(f"Output directory: {directory}")
        try:
            with self._control_lock:
                # 今回の処理中や失敗後に、前回の画像を今回の結果として返さない。
                self._last_measurement = None
                self.connect()
                result = self._meas_capture(
                    directory,
                    condition,
                    delay_ms,
                    program,
                    limits,
                    timeout,
                    cip,
                    remote_dir,
                    config,
                    layouts,
                )
                result["output_config"] = config
                snapshot = None
                if Image is not None:
                    snapshot = self._meas_snapshot(result)
                # 読込側は measurement.json の存在で保存完了を判断するため、書き終えてから改名する。
                pending = directory / "measurement.json.tmp"
                pending.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                pending.replace(directory / "measurement.json")
                self._last_measurement = snapshot
                self._logger.info(
                    f"WI5000Ctrl.meas saved {directory / 'measurement.json'}"
                )
                return result
        except Exception as exc:
            self._logger.error(f"WI5000Ctrl.meas failed ({type(exc).__name__}): {exc}")
            stream = log.open("a", encoding="utf-8")
            try:
                stream.write(f"{type(exc).__name__}: {exc}\n")
            finally:
                stream.close()
            raise

    def _meas_snapshot(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """照合済みの全 BMP を測定完了時に一度だけ読み込む。"""
        snapshot = {
            "measurement_number": result["measurement_number"],
            "result": result["result"],
            "measurements": deepcopy(result["measurements"]),
        }
        images = {}
        for key, path in result["image_paths"].items():
            image = Image.open(path, formats=["BMP"])
            try:
                # カラーパレットの番号ではなく、表示色を行列に保持する。
                if image.mode not in ("L", "RGB", "RGBA"):
                    images[key] = np.array(image.convert("RGB"))
                else:
                    images[key] = np.array(image)
            finally:
                image.close()
        snapshot["images"] = images
        return snapshot

    def get_last_measurement(self) -> Dict[str, Any]:
        """直前の測定番号、合否、測定値と全画像の行列を返す。

        このインスタンスの meas が確定した内容を複製する。保存ファイルの再読込や
        トリガー送信は行わない。get_measurement_results で過去の記録を読んでも更新しない。

        Returns:
            measurement_number、result、measurements、images を含む辞書。
            images は画像名をキーとする NumPy 配列の辞書。高さ BMP の画素値を
            物理的な高さには換算しない。

        Raises:
            RuntimeError: NumPy または Pillow がない、または保持中の結果がない場合。
        """
        self._logger.info("== WI5000Ctrl.get_last_measurement()")
        if Image is None:
            raise RuntimeError("Install wi5000[images] for image acquisition")
        snapshot = self._last_measurement
        if snapshot is None:
            raise RuntimeError("No completed measurement in memory")
        self._logger.info(
            f"Measurement {snapshot['measurement_number']}: {len(snapshot['images'])} images"
        )
        return deepcopy(snapshot)

    def get_measurement_results(
        self,
        save_dir: Union[str, Path],
    ) -> Dict[str, Any]:
        """指定先の最新の日時フォルダーから測定記録を読み込む。

        Args:
            save_dir: meas に指定した親ディレクトリ。

        Returns:
            measurement.json の辞書。旧版の height_path と contrast_path も
            image_paths にまとめ、読込先に合わせたパスを返す。原本は書き換えない。

        Raises:
            FileNotFoundError: 測定記録がない場合。最新回が未保存なら古い回で代用しない。
            ValueError: 判定や画像名の対応が不正な場合。
        """
        self._logger.info(f"== WI5000Ctrl.get_measurement_results(save_dir={save_dir})")
        try:
            result = self._get_measurement_results_load(save_dir)
        except Exception as exc:
            self._logger.error(f"WI5000Ctrl.get_measurement_results failed: {exc}")
            raise
        lines = result.get("result_lines", [])
        if result.get("parse_error"):
            self._logger.warning(
                f"WI5000Ctrl.get_measurement_results: {result['parse_error']}. "
                f"Unverified measurement text: {lines}"
            )
        elif lines and not any(
            result.get(key)
            for key in ("fields", "hardware", "metadata", "measurements", "judgments")
        ):
            self._logger.info(f"Unmapped measurement text: {lines}")
        self._logger.info(
            f"WI5000Ctrl.get_measurement_results done: {result.get('measurement_number')}"
        )
        return result

    @staticmethod
    def _get_measurement_results_load(save_dir: Union[str, Path]) -> Dict[str, Any]:
        root = Path(save_dir).resolve()
        folders = [p for p in root.glob("????????_??????_??????") if p.is_dir()]
        if not folders:
            raise FileNotFoundError(f"測定記録がありません。{root}")
        # 最新のフォルダーを先に決め、保存途中でも過去の成功回にさかのぼらない。
        folder = max(folders)
        record = folder / "measurement.json"
        if not record.is_file():
            raise FileNotFoundError(f"測定結果が未保存です。受信中または失敗。{folder}")
        result = json.loads(record.read_text(encoding="utf-8"))
        if "result" not in result:
            previous = result.pop("verdict", None)
            if previous not in ("OK", "NG"):
                raise ValueError("Missing inspection judgment")
            result["result"] = previous == "OK"
        if type(result["result"]) is not bool:
            raise ValueError("Invalid inspection judgment")
        paths = result.get("image_paths")
        if paths is None:
            paths = {
                "HEIGHT": result["height_path"],
                "CONTRAST": result["contrast_path"],
            }
        # 過去の記録は測定時の画像名で照合する。旧形式では保存済みのパスの順を使う。
        names = result.get("output_config", {}).get("image_names", list(paths))
        WI5000FTPServer.validate_image_names(names)
        if set(names) != set(paths):
            raise ValueError("Incomplete image record")
        result.update(
            WI5000Ctrl._image_paths(
                names,
                [folder / Path(paths[k]).name for k in names],
            ),
        )
        return result

    @staticmethod
    def _image_paths(names, paths):
        """出力順で保存先を対応付け、通常撮像の従来キーも維持する。"""
        mapping = dict(zip(names, map(str, paths)))
        if (
            not mapping
            or len(mapping) != len(names)
            or len(set(mapping.values())) != len(names)
        ):
            raise ValueError("Missing or duplicate image path")
        fields = {"image_paths": mapping}
        for name in ("HEIGHT", "CONTRAST"):
            if name in mapping:
                fields[f"{name.lower()}_path"] = mapping[name]
        return fields

    def _meas_config(self):
        """出力経路の選択と列定義をトリガー発行前に確定する。"""
        config = {}
        if self._format_file is not None:
            config = json.loads(Path(self._format_file).read_text(encoding="utf-8"))
        # 画像名は WI の自動命名と照合する識別子。テキスト列のように任意の別名を付けられない。
        names = config.setdefault("image_names", ["HEIGHT", "CONTRAST"])
        WI5000FTPServer.validate_image_names(names)
        if self._result_source is not None:
            config["result_source"] = self._result_source
        selected = config.setdefault("result_source", "ethernet")
        if selected not in ("ethernet", "ftp"):
            raise ValueError("result_source must be ethernet or ftp")
        layouts = {}
        for name in ("ethernet", "ftp"):
            spec = config.setdefault(name, {})
            layouts[name] = WI5000Format(
                spec,
                logger=self._logger,
                log_level=self._log_level,
            )
            enabled = spec.setdefault(
                "enabled", name == selected or bool(layouts[name].fields)
            )
            if not isinstance(enabled, bool):
                raise ValueError(f"Invalid {name} enabled flag")
        WI5000FTPServer.validate_result_file(config["ftp"])
        if not config[selected]["enabled"] and (
            selected == "ftp" or config["ftp"]["enabled"]
        ):
            raise ValueError(f"Result source {selected} is disabled")
        return config, layouts

    def _meas_capture(
        self,
        directory: Path,
        condition: Optional[int],
        delay_ms: Optional[int],
        selected_program: Optional[Tuple[int, int]],
        limits: Optional[_Limits],
        timeout: float,
        cip: Optional[Any],
        remote_dir: Optional[str],
        config: Dict[str, Any],
        layouts: Dict[str, WI5000Format],
    ) -> Dict[str, Any]:
        """受信準備を済ませてから1回だけトリガーを送り、画像を照合する。"""
        if remote_dir is None:
            # WI が撮像後すぐに FTP 転送を始めても受けられるよう、TG より先に待ち受ける。
            if not self._receiver_user or self._receiver_password is None:
                raise ValueError("Specify receiver_user and receiver_password")
            self.start_ftp_server(
                directory,
                self._receiver_user,
                self._receiver_password,
                port=self._receiver_port,
            )
        try:
            # 内部トリガーでは運転移行だけで反復撮像が始まる。
            if self.get_mode() == self.SETUP_MODE:
                self.set_mode(self.RUN_MODE)
            if selected_program is not None and self.get_program() != selected_program:
                self.set_program(*selected_program)
                if self.get_program() != selected_program:
                    raise RuntimeError("Program selection failed")
            card, program, current = self.configure_measurement(
                condition=condition,
                delay_ms=delay_ms,
            )
            self._logger.info(f"RUN SD{card} No.{program:03d} condition={current}")
            maintenance = self.is_maintenance_running()
            if maintenance:
                raise RuntimeError("Head maintenance in progress")
            applied_limits = []
            if limits:
                for tool, item, lower, upper in limits:
                    self.set_judgment_limits(tool, item, lower, upper)
                    applied_limits.append(
                        {"tool": tool, "item": item, "lower": lower, "upper": upper}
                    )
            clock = self.get_controller_time()
            if remote_dir is not None:
                # 本体から取得する場合は、TG 前から保存されていたファイルを候補から除く。
                previous = {PurePosixPath(p).name for p in self.list_files(remote_dir)}
            else:
                try:
                    # 直接転送では TG 前に届いたファイルを検出したら、撮像せずに止める。
                    early = self.receive_file(timeout=0)
                except TimeoutError:
                    pass
                else:
                    raise RuntimeError(f"Unexpected transfer before TG: {early}")

            # 受付応答は完了を保証しない。失敗時も再送しない。
            started = datetime.now().astimezone().isoformat(timespec="milliseconds")
            begin = monotonic()
            self.start_measurement(cip)
            # 受付後の待ち時間は全経路で共有し、画像やテキストの到着ごとに延長しない。
            self._waiting_for_result = True
            deadline = monotonic() + timeout
            (directory / "run.log").write_text(
                f"{started} TG accepted\n", encoding="utf-8"
            )
            self._logger.info("TG accepted")
            self._logger.info(
                f"Expecting images={config['image_names']}, "
                f"Ethernet text={config['ethernet']['enabled']}, "
                f"FTP text={config['ftp']['enabled']}"
            )
            # FTP は独立して受信中。TCP 行を保管し、画像到着後に番号を照合する。
            if config["ethernet"]["enabled"]:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("Measurement deadline reached")
                # 完全な行が届いた時点で is_busy() を解除する。画像の保存と合否の確定はこの後。
                self._driver.buffer_measurement(remaining)
                self._waiting_for_result = False
                self._logger.info("Ethernet measurement line received")
            if remote_dir is None:
                paths = self.get_images(
                    timeout=max(0, deadline - monotonic()),
                    image_names=config["image_names"],
                )
            else:
                paths = self._meas_download_images(
                    remote_dir,
                    previous,
                    directory,
                    deadline,
                    config["image_names"],
                )
            elapsed = monotonic() - begin
            # 両方の取得経路で全画像の日時・測定番号・判定を照合済みなので、先頭から共通値を読む。
            match = WI5000FTPServer.IMAGE_NAME.fullmatch(paths[0].name)
            stamp, number, _, verdict = match.groups()
            self._logger.info(
                f"Measurement {number}: received all {len(paths)} images"
            )
            output = self._meas_output(config, layouts, int(number), deadline)
            if not config["ethernet"]["enabled"]:
                self._waiting_for_result = False
            if verdict.upper() not in ("OK", "NG"):
                raise ValueError("Missing inspection judgment")
            # 画像名の総合判定を使い、テキストにも総合判定があれば照合する。数値の 0 は合格。
            passed = verdict.upper() == "OK"
            overall = output["judgments"].get("overall")
            if overall is not None and passed != (overall == 0):
                raise ValueError("Image and text judgments disagree")
            completion = "images"
            if config["image_names"] == ["HEIGHT", "CONTRAST"]:
                completion = "image_pair"
            status = None
            if cip is not None:
                status = self._meas_wait_idle(cip, deadline)
                completion += "_and_idle"
            result = {
                "result": passed,
                **output,
                "wi_ip": self._host,
                "receiver_ip": self._local_ip,
                "mode": self.RUN_MODE,
                "card": card,
                "program": program,
                "condition": current,
                "requested_delay_ms": delay_ms,
                "maintenance_before": maintenance,
                "controller_time_before": clock,
                "local_start": started,
                "image_elapsed_s": round(elapsed, 6),
                "image_timestamp": stamp,
                "measurement_number": int(number),
                "limits": applied_limits,
                **self._image_paths(config["image_names"], paths),
                "completion": completion,
                "status_after": status,
            }
            self._logger.info(
                f"Received measurement {number}: {verdict} ({completion})"
            )
            return result
        except Exception:
            # 受付後の遅着データを次の測定に混ぜない。
            self._driver.close()
            raise
        finally:
            self._waiting_for_result = False
            if remote_dir is None:
                self.stop_ftp_server()

    def _meas_output(
        self,
        config: Dict[str, Any],
        layouts: Dict[str, WI5000Format],
        number: int,
        deadline: float,
    ) -> Dict[str, Any]:
        """各受信先に処理を委譲し、選択された経路の値だけを採用する。"""
        source = config["result_source"]
        self._logger.info(
            f"WI5000Ctrl._meas_output ethernet={config['ethernet']['enabled']} "
            f"ftp={config['ftp']['enabled']} source={source}"
        )
        output = {
            "result_source": source,
            "fields": {},
            "hardware": {},
            "metadata": {},
            "measurements": {},
            "judgments": {},
            "result_lines": [],
            "other_lines": [],
        }
        # FTP の値を採用する場合も、有効な TCP 測定行を次の命令に持ち越さない。
        if config["ethernet"]["enabled"]:
            self._logger.info(f"Waiting for Ethernet measurement line {number}")
            try:
                line, values, other = self._driver.get_measurement_data(
                    layouts["ethernet"],
                    number,
                    deadline,
                )
            except (TimeoutError, socket.timeout) as exc:
                raise TimeoutError(
                    f"Measurement {number}: images complete, no matching Ethernet "
                    f"line before deadline ({exc})"
                ) from exc
            self._logger.info(f"Received Ethernet measurement line {number}")
            output["other_lines"] = other
            if source == "ethernet":
                output["result_lines"] = [line]
                output.update(values)
            else:
                output["other_lines"].append(line)
        else:
            # TCP 出力が無効なら、既に届いた完全な行だけを回収し、新しい行は待たない。
            output["other_lines"] = self._driver.get_buffered_measurement_lines()
            if not config["ftp"]["enabled"]:
                output["result_source"] = None

        if config["ftp"]["enabled"]:
            # ここで扱う FTP 設定は測定テキスト用。画像の転送は既に完了している。
            pattern = config["ftp"]["filename"]
            self._logger.info(f"Waiting for FTP measurement {number}: {pattern}")
            try:
                filename, line, values = self._ftp_server.get_measurement_data(
                    config["ftp"],
                    layouts["ftp"],
                    number,
                    deadline,
                    parse=True,
                )
            except TimeoutError as exc:
                raise TimeoutError(
                    f"Measurement {number}: images complete, no matching FTP "
                    f"record before deadline (filename={pattern})"
                ) from exc
            self._logger.info(f"Received FTP measurement {number}: {filename}")
            output["ftp_file"] = filename
            if source == "ftp":
                output["result_lines"] = [line]
                output.update(values)
        return output

    def _meas_wait_idle(self, cip: Any, deadline: float) -> Dict[str, Any]:
        """画像取得後に運転中かつ撮像・処理が終わった状態を確認する。"""
        while monotonic() < deadline:
            status = self.get_measurement_status(cip)
            if not status["run"]:
                raise RuntimeError("WI left run mode")
            if not status["busy"] and not status["exposure_busy"]:
                return status
            sleep(0.02)
        raise TimeoutError("Images saved but idle state not confirmed")

    def _meas_download_images(self, folder, previous, destination, deadline, names):
        """本体側で新たに揃った同一測定の全画像を指定順に取得する。"""
        while True:
            groups = {}
            for entry in self.list_files(folder):
                name = PurePosixPath(entry).name
                match = WI5000FTPServer.IMAGE_NAME.fullmatch(name)
                if not match or name in previous:
                    continue
                stamp, number, key, verdict = match.groups()
                group = groups.setdefault((stamp, number, verdict.upper()), {})
                key = key.upper()
                if key not in names or key in group:
                    raise ValueError(f"Unexpected image: {name}")
                group[key] = name
            if len(groups) > 1:
                raise ValueError("新しい測定画像が複数組あります")
            for group in groups.values():
                if len(group) == len(names):
                    paths = []
                    for key in names:
                        name = group[key]
                        remote = str(PurePosixPath(folder) / name)
                        paths.append(self.download_file(remote, destination / name))
                    return paths
            if monotonic() >= deadline:
                raise TimeoutError("本体側に今回の画像が揃いませんでした")
            sleep(min(1, max(0, deadline - monotonic())))

    def list_files(
        self,
        directory: str = "",
        *,
        user: str = "anonymous",
        password: str = "",
    ) -> List[str]:
        """本体側の FTP ファイルとフォルダーの名前を取得する。"""
        self._logger.info("== WI5000Ctrl.list_files()")
        self._ftp_client.connect(user, password)
        try:
            return self._ftp_client.list_files(directory)
        finally:
            self._ftp_client.close()

    def download_file(
        self,
        remote_path: str,
        save_path: Union[str, Path],
        *,
        user: str = "anonymous",
        password: str = "",
    ) -> Path:
        """WI 側の保存済みファイルを1件取得し、FTP 接続を閉じる。"""
        self._logger.info("== WI5000Ctrl.download_file()")
        self._ftp_client.connect(user, password)
        try:
            return self._ftp_client.download_file(remote_path, save_path)
        finally:
            self._ftp_client.close()

    def start_ftp_server(
        self,
        save_dir: Union[str, Path],
        user: str,
        password: str,
        *,
        port: int = 21,
    ) -> int:
        """測定前に receiver_ip で受信を開始する。保存先は既存のディレクトリ。"""
        self._logger.info(f"== WI5000Ctrl.start_ftp_server(port={port})")
        if self._local_ip is None:
            raise ValueError("Specify receiver_ip for the FTP receiver")
        if self._ftp_server is not None:
            raise RuntimeError("FTP server already started")
        server = WI5000FTPServer(
            self._local_ip,
            user,
            password,
            host=self._host,
            port=port,
            timeout=self._timeout,
            encoding=self._ftp_encoding,
            logger=self._logger,
            log_level=self._log_level,
        )
        bound_port = server.start(save_dir)
        self._ftp_server = server
        return bound_port

    def receive_file(self, timeout: Optional[float] = None) -> Path:
        """WI が送信した次の保存済みファイルのパスを返す。待ち時間は秒。"""
        self._logger.debug("== WI5000Ctrl.receive_file()")
        if self._ftp_server is None:
            self._logger.error("WI5000Ctrl.receive_file failed: FTP server not started")
            raise RuntimeError("Call start_ftp_server() first")
        return self._ftp_server.receive_file(timeout)

    def get_images(
        self,
        measurement_number: Optional[int] = None,
        timeout: float = 30.0,
        *,
        result: Optional[Dict[str, Any]] = None,
        image_names: Optional[List[str]] = None,
    ) -> Tuple[Path, ...]:
        """自動転送された画像の保存先を出力設定順で返す。

        FTP 受信時の image_names には WI の自動命名に含まれる HEIGHT、CONTRAST を
        大文字で指定する。既定はこの順の2枚。撮像回が付く場合は HEIGHT_1 のように
        数字も含める。任意名・空リスト・重複は指定できない。result 指定時は保存済みの
        設定順を使い、image_names は参照しない。

        result に meas または get_measurement_results の戻り値を渡すと、
        ファイルの存在を確認して保存先を Path のタプルで返す。画像行列は読み込まない。
        省略時は開始済み FTP サーバーの保存通知を使う。WI に転送要求は送らない。
        measurement_number は測定番号。省略時は最初に揃う組を返す。未着なら指定秒数まで待つ。
        """
        self._logger.info(f"== WI5000Ctrl.get_images(saved={result is not None})")
        if result is not None:
            paths = self._get_images_saved(result, measurement_number)
            self._logger.info(f"WI5000Ctrl.get_images loaded {len(paths)} images")
            return paths
        if self._ftp_server is None:
            raise RuntimeError("Call start_ftp_server() first")
        return self._ftp_server.get_images(
            measurement_number,
            timeout,
            image_names=image_names,
        )

    @staticmethod
    def _get_images_saved(
        result: Dict[str, Any],
        measurement_number: Optional[int] = None,
    ) -> Tuple[Path, ...]:
        """保存済みの画像を測定番号と照合し、記録順にファイルの存在を確認する。"""
        if (
            measurement_number is not None
            and measurement_number != result["measurement_number"]
        ):
            raise ValueError("測定番号が一致しません。")
        if "image_paths" in result:
            paths = tuple(Path(p) for p in result["image_paths"].values())
        else:
            paths = (Path(result["height_path"]), Path(result["contrast_path"]))
        for path in paths:
            if not path.is_file():
                raise FileNotFoundError(path)
        return paths

    def stop_ftp_server(self) -> None:
        """PC 側の FTP 受信を終了する。保存済みファイルは残す。"""
        self._logger.info("== WI5000Ctrl.stop_ftp_server()")
        if self._ftp_server is not None:
            self._ftp_server.stop()
            self._ftp_server = None

    def close(self) -> None:
        """無手順通信、FTP クライアント、FTP 受信を終了する。"""
        self._logger.info("== WI5000Ctrl.close()")
        with self._control_lock:
            try:
                self._driver.close()
            finally:
                try:
                    self._ftp_client.close()
                finally:
                    self.stop_ftp_server()


if __name__ == "__main__":
    # 実機を現行条件で1回測定する。画像と測定記録の保存まで同期的に待つ。
    from x_logger import XLogger

    example = Path(__file__).resolve().parents[2] / "example"
    config = Config(example / "config_wi5000.yml")
    save_dir = example / "local" / "results"
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name="wi5000_ctrl",
        log_mode="file",
        log_name=example / "local" / "wi5000_ctrl.log",
    )
    wi = WI5000Ctrl(config=config, logger=logger)
    try:
        result = wi.meas(save_dir)
    finally:
        wi.close()

    logger.info(f"Inspection passed = {result['result']}")
    logger.info(f"Measurement number = {result['measurement_number']}")
    for key, value in result.get("fields", {}).items():
        logger.info(f"{key} = {value}")
    if result["measurements"]:
        logger.info(f"Measurements = {result['measurements']}")
    for line in result["result_lines"]:
        logger.info(line)
    logger.info(f"Images = {result['image_paths']}")
