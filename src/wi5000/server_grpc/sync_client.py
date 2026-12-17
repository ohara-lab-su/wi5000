"""WI-5000 の同期クライアント。測定記録の保存先は利用 PC 側で決める。"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from grpc_frame.grpc_client import SyncGrpcClient

from ..config import Config
from ..wi5000_ctrl import WI5000Ctrl
from .stream import WI5000ResultStream


class WI5000GrpcClient(SyncGrpcClient):
    """同期 DeviceProxy が生成する WI-5000 クライアント。

    config 指定時は SERVER_IP、SERVER_PORT、TIMEOUT、LOGGER_LEVEL を優先する。
    close は装置 PC の共有接続を閉じる。
    """

    RUN_MODE = WI5000Ctrl.RUN_MODE
    SETUP_MODE = WI5000Ctrl.SETUP_MODE

    def __init__(
        self,
        server_ip: Optional[str] = None,
        server_port: Optional[int] = None,
        timeout_sec: Optional[float] = None,
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
        config: Optional[Config] = None,
    ) -> None:
        if config is not None:
            server_ip = config.SERVER_IP
            server_port = config.SERVER_PORT
            timeout_sec = config.TIMEOUT
            log_level = config.LOGGER_LEVEL
        else:
            if server_ip is None:
                server_ip = Config.SERVER_IP
            if server_port is None:
                server_port = Config.SERVER_PORT
            if timeout_sec is None:
                timeout_sec = Config.TIMEOUT
            if log_level is None:
                log_level = Config.LOGGER_LEVEL
        super().__init__(
            server_ip=server_ip,
            server_port=server_port,
            timeout_sec=timeout_sec,
            logger=logger,
            log_level=log_level,
        )
        # Frame がインスタンスに結合した操作のうち、利用 PC 側で処理するものだけを戻す。
        for name in dir(WI5000Ctrl):
            if name.startswith("_") or not callable(getattr(WI5000Ctrl, name)):
                continue
            if name not in self._method_table:
                super().close()
                raise RuntimeError(f"WI-5000 server API missing: {name}")
            if name in vars(WI5000GrpcClient):
                vars(self).pop(name, None)
        # 測定中のポーリングは状態変化だけを起動側で記録する。
        self._raw_is_busy._frame_silent = True
        if config is None:
            config = Config()
        self._config = config
        self._ftp_dir = None

    def close_channel(self) -> None:
        """共有の機器接続を維持して利用 PC のチャネルを閉じる。"""
        super().close()

    def meas(
        self,
        save_dir: Union[str, Path],
        *,
        condition: Optional[int] = None,
        delay_ms: Optional[int] = None,
        program: Optional[Tuple[int, int]] = None,
        limits: Optional[List[Tuple[int, int, float, float]]] = None,
        timeout: float = 60.0,
        cip: Optional[Any] = None,
        remote_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """装置 PC で1回測定し、同じ回の画像と記録を利用 PC に保存する。

        save_dir は利用 PC の親ディレクトリ。条件と timeout の意味は WI5000Ctrl.meas
        と同じ。cip=True で装置 PC の接続を使って前後の状態を確認する。

        Returns:
            利用 PC の画像パスを含む測定辞書。転送だけをやり直す場合は
            get_measurement_results の run に装置 PC の日時フォルダー名を指定する。
        """
        self._logger.info(f"== {type(self).__name__}.meas(save_dir={save_dir})")
        root = Path(save_dir).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        if cip is not None:
            cip = True
        # 装置 PC には測定条件だけを送り、利用 PC の保存先は転送時に使う。
        run = self._raw_meas(
            cip=cip,
            condition=condition,
            delay_ms=delay_ms,
            program=program,
            limits=limits,
            timeout=timeout,
            remote_dir=remote_dir,
        )
        return WI5000ResultStream._receive_measurement(
            self.stream_call,
            self._logger,
            root,
            run,
        )

    def get_last_measurement(self) -> Dict[str, Any]:
        """装置 PC が保持する直前の測定情報と全画像行列を取得する。

        再撮像やファイル保存は行わない。他のクライアントの測定でも更新される。

        Returns:
            measurement_number、result、measurements、images を持つ辞書。
            images は画像名をキーに、転送した形状と型で復元した NumPy 配列を持つ。
        """
        self._logger.info(f"== {type(self).__name__}.get_last_measurement()")
        return WI5000ResultStream._receive_images(self.stream_call, self._logger)

    def get_measurement_results(
        self,
        save_dir: Union[str, Path],
        *,
        run: Optional[str] = None,
    ) -> Dict[str, Any]:
        """保存記録と対応するファイルを再測定せずに利用 PC へ転送する。

        Args:
            save_dir: 利用 PC の保存先の親ディレクトリ。
            run: 装置 PC の日時フォルダー名（YYYYMMDD_HHMMSS_ffffff）。
                省略時は最新回を選択する。

        Returns:
            利用 PC の画像パスを含む測定辞書。

        Raises:
            FileExistsError: 同名の保存先に異なる内容がある場合。
        """
        self._logger.info(
            f"== {type(self).__name__}.get_measurement_results(run={run})",
        )
        if run is None:
            run = self._raw_get_measurement_results()
        root = Path(save_dir).expanduser().resolve()
        return WI5000ResultStream._receive_measurement(
            self.stream_call,
            self._logger,
            root,
            run,
        )

    def list_files(
        self,
        directory: str = "",
        *,
        user: str = "anonymous",
        password: str = "",
    ) -> List[str]:
        """本体 FTP の一覧を取得する。認証情報は送信しない。"""
        configured = self._ftp_account(user, password)
        return self._raw_list_files(directory, configured=configured)

    def _ftp_account(self, user, password):
        if user == "anonymous" and not password:
            return False
        if user != self._config.FTP_USER or password != self._config.FTP_PASSWORD:
            raise ValueError("Use the configured WI FTP credentials")
        return True

    def download_file(
        self,
        remote_path: str,
        save_path: Union[str, Path],
        *,
        user: str = "anonymous",
        password: str = "",
    ) -> Path:
        """本体 FTP から取得し、利用 PC の指定ファイルに保存する。"""
        configured = self._ftp_account(user, password)
        reference = self._raw_download_file(remote_path, configured=configured)
        return WI5000ResultStream._save_ftp(
            self.stream_call,
            reference,
            None,
            Path(save_path),
        )

    def start_ftp_server(
        self,
        save_dir: Union[str, Path],
        user: str,
        password: str,
        *,
        port: int = 21,
    ) -> int:
        """装置 PC で受信を開始し、利用 PC の保存先を覚える。"""
        folder = Path(save_dir).resolve()
        if not folder.is_dir():
            raise NotADirectoryError(folder)
        if (
            user != self._config.RECEIVER_USER
            or password != self._config.RECEIVER_PASSWORD
        ):
            raise ValueError("Use the configured FTP receiver credentials")
        bound = self._raw_start_ftp_server(port=port)
        self._ftp_dir = folder
        return bound

    def receive_file(self, timeout: Optional[float] = None) -> Path:
        """次の受信ファイルを利用 PC に保存する。"""
        if self._ftp_dir is None:
            raise RuntimeError("Call start_ftp_server() first")
        reference = self._raw_receive_file(timeout)
        return WI5000ResultStream._save_ftp(self.stream_call, reference, self._ftp_dir)

    def get_images(
        self,
        measurement_number: Optional[int] = None,
        timeout: float = 30.0,
        *,
        result: Optional[Dict[str, Any]] = None,
        image_names: Optional[List[str]] = None,
    ) -> Tuple[Path, ...]:
        """保存済みの画像を確認するか、FTP で届いた画像を指定順に転送する。"""
        if result is not None:
            return WI5000Ctrl._get_images_saved(result, measurement_number)
        if self._ftp_dir is None:
            raise RuntimeError("Call start_ftp_server() first")
        references = self._raw_get_images(
            measurement_number,
            timeout,
            image_names=image_names,
        )
        return tuple(
            WI5000ResultStream._save_ftp(self.stream_call, ref, self._ftp_dir)
            for ref in references
        )
