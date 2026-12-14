"""現行条件で1回測定し、自動転送される画像と測定テキストを保存する。"""

from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl

# 測定直後に表示する場合は末尾の show_images と一緒に有効にする。
# from plot import show_images


def check_settings(wi: WI5000Ctrl, logger: XLogger) -> None:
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
    logger = XLogger(
        log_level="info",
        logger_name="wi5000_meas",
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = WI5000Ctrl(
        logger=logger,
        wi_ip="192.168.10.20",
        receiver_ip="192.168.10.30",
        receiver_user="wi",
        receiver_password="",
        receiver_port=2121,
        format_file=Path(__file__).with_name("format.json"),
    )
    # 測定前に現在の設定を確認する場合に使用する。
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

    logger.info(f"Inspection passed = {result['result']}")
    images = wi.get_images(result=result)
    logger.info(f"Images = {images}")
    # preview = show_images(images, result=result)
    # logger.info(f"Preview = {preview}")
