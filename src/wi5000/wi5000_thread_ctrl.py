"""WI5000Ctrl の同期測定を専用スレッドで実行する。"""

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import copy_context
from pathlib import Path
from threading import Lock, current_thread
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Union

if __name__ == "__main__" and __spec__ is None:
    # ファイルを直接実行した場合も、このリポジトリの src を参照する。
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wi5000.wi5000_ctrl import WI5000Ctrl

if TYPE_CHECKING:
    from .server_grpc.client import WI5000GrpcClient


class WI5000ThreadCtrl:
    """直結の WI5000Ctrl または同期 DeviceProxy を1台分の測定ワーカーに渡す。

    制御インスタンスと接続の所有者は呼び出し側。測定中は同じ機器への
    操作を重ねず、shutdown() 後に直結は close()、遠隔は close_channel() を呼ぶ。
    """

    def __init__(
        self,
        ctrl: Union[WI5000Ctrl, "WI5000GrpcClient", super],
        *,
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
    ):
        if logger is None:
            if log_level is None:
                log_level = "INFO"
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._ctrl = ctrl
        self._thread = None
        self._pool = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="wi5000",
            initializer=self._register_thread,
        )
        self._lock = Lock()
        self._future: Optional[Future] = None

    def _register_thread(self) -> None:
        self._thread = current_thread()

    def is_worker_thread(self) -> bool:
        """現在の呼び出しが測定ワーカー内なら True。FTP の内部操作を識別する。"""
        return current_thread() is self._thread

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
    ) -> Future[Dict[str, Any]]:
        """同期版と同じ条件で測定を投入し、直ちに Future を返す。

        format.json の image_names は WI5000Ctrl.meas と同じく、WI の自動命名に
        含まれる大文字の HEIGHT、CONTRAST と撮像回の接尾辞を使う。任意名は使えない。
        既定は ["HEIGHT", "CONTRAST"] の2枚で、画像数を増やしても TG は1回だけ送る。
        timeout は TG 受付後の秒数。結果と例外は future.result() で受け取る。
        先行測定の画像保存中を含め、重複要求は待ち行列に入れず拒否する。
        """
        self._logger.info(f"== WI5000ThreadCtrl.meas(save_dir={save_dir})")
        # 受付判定と投入を一緒に保護する。結果受信後も画像保存中は次の測定を受け付けない。
        with self._lock:
            if self._future is not None and not self._future.done():
                self._logger.warning(
                    "WI5000ThreadCtrl.meas rejected: already measuring"
                )
                raise RuntimeError("Measurement already in progress")
            if limits is not None:
                # 呼び出し側が投入後にリストを書き換えても、今回の判定条件は変えない。
                limits = list(limits)
            # ワーカーを再利用しても、ログの転送先は呼び出しごとに引き継ぐ。
            self._future = self._pool.submit(
                copy_context().run,
                self._ctrl.meas,
                save_dir,
                condition=condition,
                delay_ms=delay_ms,
                program=program,
                limits=limits,
                timeout=timeout,
                cip=cip,
                remote_dir=remote_dir,
            )
            return self._future

    def is_busy(self) -> bool:
        """TG 受付後の結果待ちを返す。保存までの完了は future.done() で確認する。"""
        self._logger.debug("== WI5000ThreadCtrl.is_busy()")
        # 測定ワーカーに照会を並べると測定終了まで応答できないため、呼び出し元で直接読む。
        return self._ctrl.is_busy()

    def shutdown(self) -> None:
        """測定終了を待ち、ワーカーだけを解放する。機器接続は維持する。"""
        self._logger.info("== WI5000ThreadCtrl.shutdown()")
        self._pool.shutdown(wait=True)


if __name__ == "__main__":
    # 実機を現行条件で1回測定し、メインスレッドで結果待ちを照会する。
    from time import sleep

    from x_logger import XLogger

    from wi5000.config import Config

    example = Path(__file__).resolve().parents[2] / "example"
    config = Config(example / "config_wi5000.yml")
    save_dir = example / "local" / "results"
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name="wi5000_thread_ctrl",
        log_mode="file",
        log_name=example / "local" / "wi5000_thread_ctrl.log",
    )
    wi = WI5000Ctrl(config=config, logger=logger)
    worker = WI5000ThreadCtrl(wi, logger=logger)
    try:
        future = worker.meas(save_dir)
        # 結果行の受信後も画像の保存は続く。短い結果待ちは見逃す場合がある。
        previous = None
        while not future.done():
            busy = worker.is_busy()
            if busy != previous:
                logger.info(f"Busy = {busy}")
                previous = busy
            sleep(0.01)
        result = future.result()
    finally:
        worker.shutdown()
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
