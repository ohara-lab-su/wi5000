"""装置 PC の直前の測定を再測定・ファイル保存なしで表示する。"""

from pathlib import Path

import matplotlib.pyplot as plt
from x_logger import XLogger

from wi5000.config import Config
# from wi5000.server_grpc import DeviceProxy
import wi5000.server_grpc  # noqa: F401
from device_proxy_factory import DeviceProxy


def plot_measurement(result: dict) -> None:
    """get_last_measurement() の戻り値から全画像と総合判定を表示する。"""
    if result["result"]:
        decision = "OK"
    else:
        decision = "NG"
    values = [f"{name} = {value}" for name, value in result["measurements"].items()]
    title = f"WI-5000    /    #{result['measurement_number']}    /    {decision}"

    images = result["images"]
    columns = min(3, len(images))
    rows = (len(images) + columns - 1) // columns
    fig = plt.figure(figsize=(5 * columns, 4 * rows + 1 + 0.25 * len(values)))
    try:
        fig.suptitle("\n".join([title, *values]))
        for index, (name, image) in enumerate(images.items(), start=1):
            axis = fig.add_subplot(rows, columns, index)
            # 高さ BMP の表示色を維持し、画素値を物理量には換算しない。
            axis.imshow(image, cmap="gray", interpolation="nearest")
            axis.set_title(name)
            axis.set_axis_off()
        fig.tight_layout()
        if plt.get_backend().lower() != "agg":
            plt.show()
    finally:
        plt.close(fig)


if __name__ == "__main__":
    config = Config(Path(__file__).with_name("config_wi5000.yml"))
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name=config.CLIENT_LOGGER_NAME,
    )
    wi = DeviceProxy("WI5000Ctrl", config=config, logger=logger)
    try:
        last = wi.get_last_measurement()
    finally:
        wi.close_channel()
    plot_measurement(last)
