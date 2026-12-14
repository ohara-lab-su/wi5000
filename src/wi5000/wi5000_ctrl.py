"""WI-5000 の測定操作と FTP 転送を組み合わせる利用者向け API。"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from .wi5000_driver import WI5000Driver
from .wi5000_error import WI5000Error
from .wi5000_ftp_client import WI5000FTPClient
from .wi5000_ftp_server import WI5000FTPServer

__all__ = ["WI5000Ctrl", "WI5000Error"]


class WI5000Ctrl:
    """無手順通信の全操作に加え、同じ本体の FTP 取得と受信を管理する。

    host、port、local_ip、timeout、delimiter、logger は WI5000Driver と共通。
    ftp_port は本体側の FTP ポート、ftp_encoding は FTP ファイル名の文字コード。
    FTP サーバーの起動と設定変更は明示的に呼び出したときだけ行う。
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
        ftp_port: int = 21,
        ftp_encoding: str = "cp932",
    ):
        if logger is None:
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._timeout = timeout
        self._driver = WI5000Driver(
            host,
            port,
            local_ip=local_ip,
            timeout=timeout,
            delimiter=delimiter,
            logger=logger,
        )
        self._host = host
        self._local_ip = local_ip
        self._ftp_encoding = ftp_encoding
        self._ftp_client = WI5000FTPClient(
            host,
            ftp_port,
            local_ip=local_ip,
            timeout=timeout,
            encoding=ftp_encoding,
            logger=self._logger,
        )
        self._ftp_server: Optional[WI5000FTPServer] = None

    def connect(self) -> None:
        """TCP 接続する。新しい接続では以前の未取得結果を破棄する。"""
        self._driver.connect()

    def read_result(self, timeout: Optional[float] = None) -> bytes:
        """Ethernet（無手順）の受信行を終端を除くバイト列で返す（6-6）。

        timeout は受信待ち秒数。省略時は接続時の指定を使う。
        コマンドは送信しない。保管済みの行があれば古い順に返す。
        直前のトリガーとの対応や測定完了は判定しない。
        本体で出力項目を設定する必要があり、初期設定では何も出力されない。
        """
        return self._driver.read_result(timeout)

    def read_result_text(
        self,
        timeout: Optional[float] = None,
        encoding: str = "cp932",
    ) -> str:
        """結果を1行読み、区切りや符号を保った文字列で返す（6-6）。"""
        return self._driver.read_result_text(timeout, encoding)

    def wait_for_measurement(
        self,
        expected_count: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> Tuple[int, str]:
        """測定回数付きの結果出力を待ち、測定回数と結果行全体を返す（6-6）。

        本体の Ethernet 出力を「測定回数,測定値,…」の順に設定する。
        expected_count 省略時は次の結果を受け取る。指定時は番号の不一致を
        エラーにする。行は消費するので read_result を重ねて呼ぶ必要はない。
        """
        return self._driver.wait_for_measurement(expected_count, timeout)

    def echo(self, text: str = "WI5000") -> str:
        """EC で半角英数字 1～128 文字の往復を確認し、返信文字列を返す（9-17）。"""
        return self._driver.echo(text)

    def get_mode(self) -> int:
        """RM で設定モード（0）または運転モード（1）を返す（9-6）。"""
        return self._driver.get_mode()

    def is_maintenance_running(self) -> bool:
        """RMS でメンテナンス実行中か確認する（9-9）。"""
        return self._driver.is_maintenance_running()

    def get_program(self) -> Tuple[int, int]:
        """運転中に PR で SD カード番号と検査設定番号を返す（9-7）。"""
        return self._driver.get_program()

    def set_program(self, card: int, number: int) -> None:
        """運転中に PW で検査設定を切り換える（9-7）。

        未保存の変更は破棄され、切り換え成功時に環境設定が保存される。
        """
        self._driver.set_program(card, number)

    def run_mode(self) -> None:
        """R0 で運転へ移行する。内部トリガーでは反復撮像が始まる（3-4、9-4）。"""
        self._driver.run_mode()

    def setup_mode(self) -> None:
        """S0 で設定モードに移行する。未出力の結果は失われ得る（3-4、9-5）。"""
        self._driver.setup_mode()

    def get_execution_condition(self) -> int:
        """運転中に EXR で有効な実行条件番号（0～99）を読む（9-11）。"""
        return self._driver.get_execution_condition()

    def set_execution_condition(self, number: int) -> None:
        """運転中に EXW で既存の実行条件番号を選ぶ（6-18、9-10）。"""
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
        self._driver.set_trigger_delay(delay_ms, capture)

    def get_measurement_status(self, cip: Any) -> Dict[str, bool]:
        """EtherNet/IP の入力 Assembly 100 属性 3 を読み取る（9-72、9-74）。

        Args:
            cip: 同じ本体に接続済みの pycomm3.CIPDriver。無手順通信とは別接続。

        Returns:
            9-72 の割付に従う信号の瞬時値。exposure_busy は撮像中、
            busy は測定処理またはコマンド処理中。ready はトリガー受付可。
            run は運転モード。各信号の OFF だけでは測定完了を判定できない。
        """
        return self._driver.get_measurement_status(cip)

    def trigger(self) -> None:
        """外部トリガーの Ethernet 入力で撮像を開始する（3-4、3-5、9-4）。"""
        self._driver.trigger()

    def set_trigger_enabled(self, enabled: bool) -> None:
        """TE で次のトリガーを許可または禁止する（3-4、9-14）。

        False で全トリガー入力を停止し、READY が OFF になる。受付済みの
        測定は取り消さず、結果出力は継続する。True で入力を再許可する。
        """
        self._driver.set_trigger_enabled(enabled)

    def set_output_enabled(self, enabled: bool) -> None:
        """運転中に OE で結果・画像の出力を一括制御する（96M16364、9-14）。

        False は出力バッファーをクリアし、端子出力にも影響する。
        True は次回トリガーから結果出力を再開する。出力項目や転送先は変更しない。
        """
        self._driver.set_output_enabled(enabled)

    def export_history_images(
        self,
        measurement: Union[int, str] = "NW",
        *,
        ng_only: bool = False,
        usb_hdd: bool = False,
    ) -> None:
        """運転中に HS で本体履歴を外部媒体へ書き出す（96M16364、9-16）。

        Args:
            measurement: 測定回数、最新の "NW"、または全件の "AL"。
            ng_only: True で総合 NG 履歴を選択する。
            usb_hdd: False は SD2、True は USB HDD に書き出す。

        本体の wi/hist/検査設定番号/年月日_時分秒 に同名ファイルがあれば
        上書きする。FTP 送信や PC への保存は行わない。
        """
        self._driver.export_history_images(
            measurement,
            ng_only=ng_only,
            usb_hdd=usb_hdd,
        )

    def clear_error(self) -> None:
        """CE でエラー状態を解除する（9-6）。"""
        self._driver.clear_error()

    def save_settings(self) -> None:
        """運転中に SS で現在の検査設定と環境設定を保存する（9-5）。"""
        self._driver.save_settings()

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
        self._logger.info("Checking measurement settings")
        if condition is not None:
            if type(condition) is not int or not 0 <= condition <= 99:
                raise ValueError("Execution condition must be 0 to 99")
        if delay_ms is not None:
            if type(delay_ms) is not int or not 0 <= delay_ms <= 999:
                raise ValueError("Delay must be 0 to 999 ms")
        if self.get_mode() != 1:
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
        接続済み CIPDriver があれば測定直前の READY と BUSY も確認する。
        入力禁止は自動解除しない。
        """
        self._logger.info("Starting single measurement")
        if self.get_mode() == 0:
            self.run_mode()
            if self.get_mode() != 1:
                raise RuntimeError("Failed to enter run mode")
        if cip is not None:
            status = self.get_measurement_status(cip)
            if not status["ready"] or status["busy"] or status["exposure_busy"]:
                raise RuntimeError(f"Not ready to trigger: {status}")
        if self._driver.has_pending_data():
            raise RuntimeError("Unread data before trigger")
        self.trigger()

    def list_files(
        self,
        directory: str = "",
        *,
        user: str = "anonymous",
        password: str = "",
    ) -> List[str]:
        """本体側の FTP ファイルとフォルダーの名前を取得する。"""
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
        """測定前に local_ip で受信を開始する。保存先は既存のディレクトリ。"""
        if self._local_ip is None:
            raise ValueError("Specify local_ip for the FTP receiver")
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
        )
        bound_port = server.start(save_dir)
        self._ftp_server = server
        return bound_port

    def receive_file(self, timeout: Optional[float] = None) -> Path:
        """WI が送信した次の保存済みファイルのパスを返す。待ち時間は秒。"""
        if self._ftp_server is None:
            raise RuntimeError("Call start_ftp_server() first")
        return self._ftp_server.receive_file(timeout)

    def receive_images(
        self,
        measurement: Optional[int] = None,
        timeout: float = 30.0,
    ) -> Tuple[Path, Path]:
        """高さ、コントラスト順に BMP のパスを返す。測定回数省略時は最初に揃う組を返す。"""
        if self._ftp_server is None:
            raise RuntimeError("Call start_ftp_server() first")
        return self._ftp_server.receive_images(measurement, timeout)

    def stop_ftp_server(self) -> None:
        """PC 側の FTP 受信を終了する。保存済みファイルは残す。"""
        if self._ftp_server is not None:
            self._ftp_server.stop()
            self._ftp_server = None

    def close(self) -> None:
        """無手順通信、FTP クライアント、FTP 受信を終了する。"""
        try:
            self._driver.close()
        finally:
            try:
                self._ftp_client.close()
            finally:
                self.stop_ftp_server()
