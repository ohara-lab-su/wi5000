"""同じサーバーで実行中の meas() が結果待ちかを1回照会する。"""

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
        # 本体信号を読む場合のみ EtherNet/IP が必要。
        # status = wi.get_measurement_status()
        # logger.info(f"Status = {status}")
        busy = wi.is_busy()
        logger.info(f"Busy = {busy}")
    finally:
        wi.close_channel()
