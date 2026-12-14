"""撮像中または処理中かを1回照会する。"""

from pathlib import Path

from x_logger import XLogger

from wi5000.config import Config
from wi5000.server_grpc import DeviceProxy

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
        # 信号の内訳が必要なら、下の2行を次の2行に置き換える。
        # status = wi.get_measurement_status()
        # logger.info(f"Status = {status}")
        busy = wi.is_busy()
        logger.info(f"Busy = {busy}")
    finally:
        wi.close_channel()
