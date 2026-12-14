"""現行条件で1回測定し、自動転送される画像と測定テキストを保存して表示する。"""

from pathlib import Path

from x_logger import XLogger

from plot_measurement import plot_measurement
from wi5000.config import Config
from wi5000.server_grpc import DeviceProxy, WI5000GrpcClient


def check_settings(wi: WI5000GrpcClient, logger: XLogger) -> None:
    """測定せず、接続、本体時刻、モード、運転時の測定条件を確認する。"""
    wi.connect()
    try:
        logger.info(f"Echo = {wi.echo()}")
        logger.info(f"Controller time = {wi.get_controller_time()}")
        mode = wi.get_mode()
        logger.info(f"Mode = {mode}")
        if mode == wi.RUN_MODE:
            logger.info(f"SD, program, condition = {wi.configure_measurement()}")
            logger.info(f"Maintenance running = {wi.is_maintenance_running()}")
    finally:
        wi.close()


if __name__ == "__main__":
    config = Config(Path(__file__).with_name("config_wi5000.yml"))
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name=config.CLIENT_LOGGER_NAME,
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = DeviceProxy("WI5000Ctrl", config=config, logger=logger)
    try:
        # 測定前に設定を確認する例。終了時に装置 PC の共有接続を閉じる。
        # check_settings(wi, logger)
        # 両経路を有効にした場合、採用元だけを変更できる。
        # wi.set_result_source("ftp")
        save_dir = Path(__file__).parent / "results"
        # 事前設定の例。登録済みの検査設定・ツール番号・単位を確認してから使う。
        # wi.set_meas_defaults(program=(1, 2), condition=1, delay_ms=10)
        # 判定公差の例（ツール1、平均高さH、下限、上限）。本体の設定を書き換える。
        # result = wi.meas(save_dir, limits=[(1, 8087, -0.01, 0.01)])
        # meas はいずれか1行だけ実行する。明示した項目は事前設定より優先する。
        # result = wi.meas(save_dir, condition=1, delay_ms=10)
        result = wi.meas(save_dir)
        last = wi.get_last_measurement()
    finally:
        wi.close_channel()

    logger.info(f"Inspection passed = {result['result']}")
    logger.info(f"Measurements = {result['measurements']}")
    logger.info(f"Images = {result['image_paths']}")
    plot_measurement(last)
