"""最新回の測定結果と画像パスを確認する。実機には接続しない。"""

from pathlib import Path

from x_logger import XLogger

from wi5000.config import Config
# from wi5000.server_grpc import DeviceProxy
import wi5000.server_grpc  # noqa: F401
from device_proxy_factory import DeviceProxy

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
        result = wi.get_measurement_results(Path(__file__).parent / "results")
        images = wi.get_images(result=result)
    finally:
        wi.close_channel()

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
