"""WI 本体に接続する PC 側の gRPC サーバー。"""

import logging
from pathlib import Path
from threading import Lock, get_ident
from time import monotonic
from typing import Any, Optional
from uuid import uuid4

from grpc_frame.grpc_server import create_grpc_server

from ..config import Config
from ..wi5000_ctrl import WI5000Ctrl
from .stream import WI5000ResultStream


class WI5000GrpcServer(WI5000Ctrl):
    """WI5000Ctrl の全操作を公開し、保存先を装置 PC 内に限定する。"""

    def __init__(self, save_dir, *, config=None, **kwargs):
        super().__init__(config=config, **kwargs)
        if config is None:
            config = Config()
        self._config = config
        self._root = Path(save_dir).resolve()
        self._lock = Lock()
        self._measuring_thread = None
        self._last_signals = None

    def meas(
        self,
        *,
        condition=None,
        delay_ms=None,
        program=None,
        limits=None,
        timeout=60.0,
        cip=None,
        remote_dir=None,
    ):
        """1回測定し、転送対象を一意に決める保存ディレクトリ名を返す。"""
        started = monotonic()
        self._logger.info(
            f"== WI5000GrpcServer.meas(condition={condition}, delay_ms={delay_ms}, "
            f"program={program}, timeout={timeout}, remote_dir={remote_dir!r})",
        )
        if not self._lock.acquire(blocking=False):
            self._logger.warning("WI5000GrpcServer.meas rejected: already measuring")
            raise RuntimeError("Measurement already in progress")
        try:
            self._measuring_thread = get_ident()
            result = super().meas(
                self._root,
                condition=condition,
                delay_ms=delay_ms,
                program=program,
                limits=limits,
                timeout=timeout,
                cip=cip,
                remote_dir=remote_dir,
            )
            run = Path(next(iter(result["image_paths"].values()))).parent.name
            self._logger.info(
                f"WI5000GrpcServer.meas saved run={run}, "
                f"measurement={result['measurement_number']}, passed={result['result']}, "
                f"source={result.get('result_source')}, values={len(result['measurements'])}, "
                f"images={len(result['image_paths'])}, elapsed={monotonic() - started:.3f}s",
            )
            return run
        except Exception as exc:
            self._logger.error(
                f"WI5000GrpcServer.meas failed after {monotonic() - started:.3f}s: "
                f"{type(exc).__name__}: {exc}",
            )
            raise
        finally:
            self._measuring_thread = None
            self._lock.release()

    def get_measurement_results(self):
        """再測定せず、最新回の保存完了を確認する。"""
        self._logger.info("== WI5000GrpcServer.get_measurement_results()")
        result = super().get_measurement_results(self._root)
        run = Path(next(iter(result["image_paths"].values()))).parent.name
        self._logger.info(
            f"WI5000GrpcServer.get_measurement_results run={run}, "
            f"measurement={result['measurement_number']}, passed={result['result']}",
        )
        return run

    def get_measurement_status(self, cip=None):
        """接続オブジェクトを転送せず、装置 PC で状態を読む。"""
        status = super().get_measurement_status()
        signals = (status["run"], status["exposure_busy"], status["busy"])
        if signals != self._last_signals:
            self._last_signals = signals
            self._logger.info(
                f"WI5000GrpcServer.get_measurement_status run={signals[0]}, "
                f"exposure_busy={signals[1]}, busy={signals[2]}",
            )
        return status

    def _ftp_folder(self):
        if (self._root / "ftp").is_symlink():
            raise ValueError("Invalid FTP directory")
        folder = self._root / "ftp" / uuid4().hex
        folder.mkdir(parents=True)
        return folder

    def start_ftp_server(self, save_dir=None, user=None, password=None, *, port=21):
        """測定内部では測定先、単独受信では専用フォルダーを使う。"""
        if self._measuring_thread != get_ident():
            save_dir = self._ftp_folder()
            user = self._receiver_user
            password = self._receiver_password
        return super().start_ftp_server(save_dir, user, password, port=port)

    def list_files(self, directory="", *, configured=False):
        """認証情報は装置 PC の設定を使う。"""
        if configured:
            return super().list_files(
                directory,
                user=self._config.FTP_USER,
                password=self._config.FTP_PASSWORD,
            )
        return super().list_files(directory)

    def download_file(self, remote_path, save_path=None, *, configured=False):
        """取得したファイルの転送用識別子を返す。"""
        if self._measuring_thread == get_ident():
            return super().download_file(remote_path, save_path)
        target = self._ftp_folder() / "download"
        if configured:
            path = super().download_file(
                remote_path,
                target,
                user=self._config.FTP_USER,
                password=self._config.FTP_PASSWORD,
            )
        else:
            path = super().download_file(remote_path, target)
        return [path.parent.name, path.name]

    def receive_file(self, timeout=None):
        """単独受信時は転送元を返し、測定内部では元の Path を使う。"""
        path = super().receive_file(timeout)
        if self._measuring_thread == get_ident():
            return path
        return [path.parent.name, path.name]

    def get_images(self, measurement_number=None, timeout=30.0, *, image_names=None):
        """FTP 受信した画像を指定順に返す。"""
        paths = super().get_images(measurement_number, timeout, image_names=image_names)
        if self._measuring_thread == get_ident():
            return paths
        return [[path.parent.name, path.name] for path in paths]


def wi5000_grpc_server(
    *,
    grpc_host: Optional[str] = None,
    grpc_port: Optional[int] = None,
    save_dir,
    ctrl: Optional[WI5000GrpcServer] = None,
    config: Optional[Config] = None,
    logger: Optional[Any] = None,
    log_level: Optional[str] = None,
):
    """WI-5000 の同期 gRPC サーバーを起動し、停止まで待つ。

    起動だけでは機器に接続せず、測定も開始しない。認証と暗号化のない
    サービスのため信頼できる隔離 LAN で使用する。

    Args:
        grpc_host: 装置 PC の待受アドレス。
        grpc_port: gRPC の待受ポート。
        save_dir: 装置 PC に測定記録と画像を保存する親ディレクトリ。
        ctrl: 同じ保存先を使う初期化済みの WI5000GrpcServer。
            省略時は新規生成する。終了時に機器接続を閉じる。
        config: 待受設定とログレベルを優先する Config。新規生成時は機器設定にも使う。
        logger: 起動側で設定したロガー。
        log_level: ロガー未指定時に使うログレベル。
    """
    if config is not None:
        grpc_host = config.SERVER_HOST
        grpc_port = config.SERVER_PORT
        log_level = config.LOGGER_LEVEL
    else:
        if grpc_host is None:
            grpc_host = Config.SERVER_HOST
        if grpc_port is None:
            grpc_port = Config.SERVER_PORT
        if log_level is None:
            log_level = Config.LOGGER_LEVEL
    if logger is None and isinstance(ctrl, WI5000GrpcServer):
        logger = ctrl._logger
    if logger is None:
        logging.basicConfig(level=log_level.upper())
        logger = logging.getLogger(__name__)
    # Frame の定型ログには RPC の全引数が含まれる。警告以上だけを同じ出力先に送る。
    frame_logger = getattr(logger, "logger", logger)
    if isinstance(frame_logger, logging.Logger):
        frame_logger = frame_logger.getChild("grpc_frame")
        frame_logger.setLevel(logging.WARNING)
    address = f"{grpc_host}:{grpc_port}"
    logger.info(
        f"== wi5000_grpc_server(bind={address}, save_dir={Path(save_dir).resolve()})"
    )
    server = None
    try:
        if ctrl is None:
            ctrl = WI5000GrpcServer(
                save_dir,
                config=config,
                logger=logger,
                log_level=log_level,
            )
        elif (
            not isinstance(ctrl, WI5000GrpcServer)
            or ctrl._root != Path(save_dir).resolve()
        ):
            raise ValueError("ctrl must be a WI5000GrpcServer with the same save_dir")
        server = create_grpc_server(
            ctrl_obj=ctrl,
            stream_obj=WI5000ResultStream(
                save_dir,
                ctrl=ctrl,
                logger=logger,
                log_level=log_level,
            ),
            logger=frame_logger,
            log_level=log_level,
            max_workers=6,
        )
        port = server.add_insecure_port(address)
        if not port:
            raise RuntimeError(f"Cannot bind {address}")
        logger.info(f"WI5000 gRPC bind OK: {grpc_host}:{port}")
        server.start()
        logger.info(f"WI5000 gRPC listening on {grpc_host}:{port}")
        server.wait_for_termination()
    except KeyboardInterrupt:
        logger.info("WI5000 gRPC shutdown requested")
    except Exception as exc:
        logger.error(f"WI5000 gRPC failed at {address}: {type(exc).__name__}: {exc}")
        raise
    finally:
        if server is not None:
            logger.info("WI5000 gRPC stopping, waiting for active measurement")
            try:
                try:
                    server.stop(grace=5).wait()
                finally:
                    # RPC のキャンセルで実機の測定処理は止まらない。接続の解放を待ち合わせる。
                    with ctrl._lock:
                        ctrl.close()
            except Exception as exc:
                logger.error(
                    f"WI5000 gRPC shutdown failed: {type(exc).__name__}: {exc}"
                )
                raise
            logger.info("WI5000 gRPC stopped, device connections closed")
