"""撮像中または処理中かを1回照会する。"""

from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

if __name__ == "__main__":
    config = Config(Path(__file__).resolve().parents[1] / "config_wi5000.yml")
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name="wi5000_is_busy",
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = WI5000Ctrl(config=config, logger=logger)
    # 信号の内訳が必要なら、下の2行を次の2行に置き換える。
    # status = wi.get_measurement_status()
    # logger.info(f"Status = {status}")
    busy = wi.is_busy()
    logger.info(f"Busy = {busy}")
