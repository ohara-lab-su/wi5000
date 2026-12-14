"""最新回の測定結果と画像を表示する。実機には接続しない。"""

from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl
from plot import show_images

if __name__ == "__main__":
    logger = XLogger(
        log_level="info",
        logger_name="wi5000_get_measurement_results",
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = WI5000Ctrl(logger=logger)
    result = wi.get_measurement_results(Path(__file__).parent / "results")
    logger.info(f"Inspection passed = {result['result']}")
    logger.info(f"Hardware counters = {result['hardware']}")
    logger.info(f"Metadata = {result['metadata']}")
    logger.info(f"Measurements = {result['measurements']}")
    logger.info(f"Judgments = {result['judgments']}")
    logger.info(f"Received lines = {len(result['result_lines'])}")
    preview = show_images(wi.get_images(result=result), result=result)
    logger.info(f"Preview = {preview}")
