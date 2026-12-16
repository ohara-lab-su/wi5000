"""撮像せずに運転モードまたは設定モードを照会する。"""

from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

if __name__ == "__main__":
    config = Config(Path(__file__).resolve().parents[1] / "config_wi5000.yml")
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name="wi5000_get_mode",
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = WI5000Ctrl(config=config, logger=logger)
    try:
        mode = wi.get_mode()
        logger.info(f"mode = {mode}")
    finally:
        wi.close()
