"""WI-5000 の同期クライアント。測定記録の保存先は利用 PC 側で決める。"""

import filecmp
import json
import os
import re
from math import prod
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from grpc_frame.grpc_client import GrpcClient

from ..config import Config
from ..wi5000_ctrl import WI5000Ctrl


class WI5000GrpcClient(GrpcClient):
    """同期 DeviceProxy が生成する WI-5000 クライアント。

    config 指定時は SERVER_IP、SERVER_PORT、TIMEOUT、LOGGER_LEVEL を優先する。
    利用 PC の終了時は close_channel を呼ぶ。close は装置 PC の共有接続を閉じる。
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
        self._local = WI5000Ctrl(logger=self._logger, log_level=log_level)
        if config is None:
            config = Config()
        self._config = config
        self._ftp_dir = None

    def close_channel(self) -> None:
        """共有の機器接続を維持して利用 PC のチャネルを閉じる。"""
        super().close()

    def is_busy(self, cip: Optional[Any] = None) -> bool:
        """同じサーバーで進行中の測定が結果待ちかを照会する。"""
        return self._raw_is_busy()

    def get_measurement_status(self, cip: Optional[Any] = None) -> Dict[str, Any]:
        """接続オブジェクトは利用 PC から送らない。"""
        return self._raw_get_measurement_status()

    def start_measurement(self, cip: Optional[Any] = None) -> None:
        """cip 指定時は装置 PC で開始前の状態を照会する。"""
        if cip is not None:
            cip = True
        self._raw_start_measurement(cip)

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
        と同じ。cip 指定時の状態確認には装置 PC の接続を使う。

        Returns:
            利用 PC の画像パスを含む測定辞書。転送だけをやり直す場合は
            get_measurement_results の run に装置 PC の日時フォルダー名を指定する。
        """
        self._logger.info(f"== WI5000GrpcClient.meas(save_dir={save_dir})")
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
        return self._receive(root, run)

    def get_last_measurement(self) -> Dict[str, Any]:
        """装置 PC が保持する直前の測定情報と全画像行列を取得する。

        再撮像やファイル保存は行わない。他のクライアントの測定でも更新される。

        Returns:
            measurement_number、result、measurements、images を持つ辞書。
            images は画像名をキーに、転送した形状と型で復元した NumPy 配列を持つ。
        """
        self._logger.info("== WI5000GrpcClient.get_last_measurement()")
        chunks = self.stream_call("get_last_measurement")
        try:
            result = next(chunks, None)
            if (
                not isinstance(result, dict)
                or type(result.get("measurement_number")) is not int
                or type(result.get("result")) is not bool
                or not isinstance(result.get("measurements"), dict)
            ):
                raise ValueError("Invalid measurement metadata")
            names = result.pop("image_names", None)
            if not isinstance(names, list) or not names:
                raise ValueError("Missing image names")
            images = {}
            for name in names:
                if not isinstance(name, str) or not name or name in images:
                    raise ValueError("Invalid image name")
                header = next(chunks, None)
                if not isinstance(header, dict) or header.get("name") != name:
                    raise ValueError(f"Missing image: {name}")
                shape = tuple(header["shape"])
                if (
                    header["dtype"] != "|u1"
                    or len(shape) not in (2, 3)
                    or (len(shape) == 3 and shape[2] not in (3, 4))
                    or any(type(n) is not int or n <= 0 for n in shape)
                ):
                    raise ValueError(f"Invalid image format: {name}")
                # 検証済みの uint8 は1要素1バイト。形状から今回の画像の終端を求める。
                size = prod(shape)
                data = bytearray()
                while len(data) < size:
                    chunk = next(chunks, None)
                    if not isinstance(chunk, bytes) or not chunk:
                        raise ValueError(f"Incomplete image: {name}")
                    data.extend(chunk)
                if len(data) != size:
                    raise ValueError(f"Invalid image size: {name}")
                images[name] = np.frombuffer(data, dtype=np.uint8).reshape(shape)
            if next(chunks, None) is not None:
                raise ValueError("Unexpected image data")
            result["images"] = images
            self._logger.info(f"Received {len(images)} images")
            return result
        finally:
            chunks.close()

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
        self._logger.info(f"== WI5000GrpcClient.get_measurement_results(run={run})")
        if run is None:
            run = self._raw_get_measurement_results()
        return self._receive(Path(save_dir).expanduser().resolve(), run)

    def list_files(
        self, directory: str = "", *, user: str = "anonymous", password: str = ""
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
        return self._save_ftp(reference, Path(save_path))

    def start_ftp_server(
        self, save_dir: Union[str, Path], user: str, password: str, *, port: int = 21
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
        return self._save_ftp(self._raw_receive_file(timeout))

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
            return self._local.get_images(measurement_number, timeout, result=result)
        if self._ftp_dir is None:
            raise RuntimeError("Call start_ftp_server() first")
        references = self._raw_get_images(
            measurement_number,
            timeout,
            image_names=image_names,
        )
        return tuple(self._save_ftp(ref) for ref in references)

    def _save_ftp(self, reference, destination=None):
        folder, name = reference
        if (
            not name
            or name in (".", "..")
            or Path(name).name != name
            or PureWindowsPath(name).name != name
            or ":" in name
        ):
            raise ValueError("Invalid FTP filename")
        if destination is None:
            destination = self._ftp_dir / name
        staging = TemporaryDirectory(dir=destination.parent)
        try:
            pending = Path(staging.name)
            self._receive_files(pending, self.stream_call("ftp_file", folder, name))
            files = list(pending.iterdir())
            if len(files) != 1 or files[0].name != name:
                raise ValueError("Unexpected FTP file")
            os.link(files[0], destination)
            return destination
        finally:
            staging.cleanup()

    def _receive(self, root: Path, run: str):
        if not re.fullmatch(r"[0-9]{8}_[0-9]{6}_[0-9]{6}", run):
            raise ValueError("Invalid measurement directory")
        folder = root / run
        root.mkdir(parents=True, exist_ok=True)
        self._logger.info(f"Receiving measurement {run} in {root}")
        # 不完全な転送を最新の測定記録として公開しないよう、検証までは一時領域に置く。
        staging = TemporaryDirectory(dir=root)
        try:
            pending = Path(staging.name) / run
            pending.mkdir()
            self._receive_files(pending, self.stream_call("get_images", run))
            result = self._local.get_measurement_results(staging.name)
            paths = self.get_images(result=result)
            if not paths or any(not path.stat().st_size for path in paths):
                raise ValueError("Missing measurement image")
            if (
                result.get("ftp_file")
                and not (pending / Path(result["ftp_file"]).name).is_file()
            ):
                raise ValueError("Missing FTP record")
            # 装置 PC や一時領域のパスを残さず、利用 PC で確定する保存先を記録する。
            result.update(
                WI5000Ctrl._image_paths(
                    list(result["image_paths"]),
                    [folder / path.name for path in paths],
                ),
            )
            (pending / "measurement.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            if folder.exists():
                # 同一回の再表示では利用者が作った preview.png も保持する。
                for path in pending.iterdir():
                    existing = folder / path.name
                    if (
                        folder.is_symlink()
                        or existing.is_symlink()
                        or not existing.is_file()
                        or not filecmp.cmp(path, existing, shallow=False)
                    ):
                        raise FileExistsError(folder)
            else:
                pending.rename(folder)
            self._logger.info(f"WI5000GrpcClient saved {folder}")
            return result
        except Exception as exc:
            self._logger.error(f"WI5000GrpcClient transfer failed for {run}: {exc}")
            raise
        finally:
            staging.cleanup()

    def _receive_files(self, pending: Path, chunks) -> None:
        """各ファイルの宣言サイズまで受け取り、途中で切れたら中止する。"""
        try:
            for header in chunks:
                name = header["name"]
                if (
                    name in ("", ".", "..")
                    or Path(name).name != name
                    or PureWindowsPath(name).name != name
                    or ":" in name
                ):
                    raise ValueError("Invalid measurement filename")
                remaining = header["size"]
                if type(remaining) is not int or remaining < 0:
                    raise ValueError("Invalid measurement size")
                target = (pending / name).open("xb")
                try:
                    while remaining > 0:
                        data = next(chunks, None)
                        if (
                            not isinstance(data, bytes)
                            or not data
                            or len(data) > remaining
                        ):
                            raise ValueError(f"Incomplete transfer: {name}")
                        target.write(data)
                        remaining -= len(data)
                finally:
                    target.close()
        finally:
            chunks.close()
