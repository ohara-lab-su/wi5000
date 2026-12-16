"""同じ WI5000Ctrl の結果待ちを照会する。単独起動時は未測定のため False。"""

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
    # 別プロセスの測定は見えない。本体信号を読む場合のみ EtherNet/IP が必要。
    # status = wi.get_measurement_status()
    # logger.info(f"Status = {status}")
    busy = wi.is_busy()
    logger.info(f"Busy = {busy}")
