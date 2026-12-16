"""最新回の測定結果と画像パスを確認する。実機には接続しない。"""

from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

if __name__ == "__main__":
    config = Config(Path(__file__).resolve().parents[1] / "config_wi5000.yml")
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name="wi5000_get_measurement_results",
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = WI5000Ctrl(config=config, logger=logger)
    result = wi.get_measurement_results(Path(__file__).parent / "results")
    images = wi.get_images(result=result)

    logger.info(f"Inspection passed = {result['result']}")
    logger.info(f"Measurement number = {result['measurement_number']}")
    for key, value in result.get("fields", {}).items():
        logger.info(f"{key} = {value}")
    logger.info(f"Hardware counters = {result['hardware']}")
    logger.info(f"Metadata = {result['metadata']}")
    if result["measurements"]:
        logger.info(f"Measurements = {result['measurements']}")
    for line in result["result_lines"]:
        logger.info(line)
    logger.info(f"Judgments = {result['judgments']}")
    logger.info(f"Images = {images}")
