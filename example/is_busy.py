"""撮像中または処理中かを1回照会する。"""

from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl

if __name__ == "__main__":
    logger = XLogger(
        log_level="info",
        logger_name="wi5000_is_busy",
        log_mode="file",
        log_name=Path(__file__).with_suffix(".log"),
    )
    wi = WI5000Ctrl(logger=logger, wi_ip="192.168.10.20")
    # 信号の内訳が必要なら、下の2行を次の2行に置き換える。
    # status = wi.get_measurement_status()
    # logger.info(f"Status = {status}")
    busy = wi.is_busy()
    logger.info(f"Busy = {busy}")
