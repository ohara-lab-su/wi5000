"""WI の測定結果を比較表示する。単独実行時は最新の保存結果を使用する。"""

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import matplotlib.pyplot as plt
from x_logger import XLogger

from wi5000 import WI5000Ctrl


def show_images(
    images: Tuple[Path, Path],
    *,
    result: Optional[Dict[str, Any]] = None,
) -> Path:
    """高さ・コントラストと、指定時は検査合否・測定値を表示してプレビューのパスを返す。"""
    height, contrast = images
    preview = height.parent / "preview.png"
    title = "WI-5000"
    color = "#203349"
    values = []
    if result is not None:
        if result["result"]:
            decision = "OK"
            color = "#097653"
        else:
            decision = "NG"
            color = "#b52a33"
        title = f"WI-5000    /    #{result['measurement_number']}    /    {decision}"
        for name, value in result["measurements"].items():
            values.append(f"{name} = {value}")

    figure, axes = plt.subplots(1, 2, figsize=(10, 5.6 + 0.25 * len(values)))
    try:
        figure.suptitle(title, color=color, fontsize=16, fontweight="bold")
        for axis, path, label in (
            (axes[0], height, "Height"),
            (axes[1], contrast, "Contrast"),
        ):
            # 高さ BMP の表示色を維持し、画素値を物理量には換算しない。
            axis.imshow(plt.imread(path), cmap="gray", interpolation="nearest")
            axis.set_title(label, color="#203349")
            axis.set_axis_off()
        bottom = 0.0
        if values:
            bottom = (0.25 * len(values) + 0.25) / figure.get_figheight()
            figure.text(0.5, 0.02, "\n".join(values), ha="center", va="bottom")
        figure.tight_layout(rect=(0, bottom, 1, 1))
        if not preview.exists():
            figure.savefig(preview, dpi=150)
        if plt.get_backend().lower() != "agg":
            plt.show()
        return preview
    finally:
        plt.close(figure)


if __name__ == "__main__":
    logger = XLogger(log_level="info", logger_name="wi5000_plot")
    wi = WI5000Ctrl(logger=logger)
    result = wi.get_measurement_results(Path(__file__).parent / "results")
    preview = show_images(wi.get_images(result=result), result=result)
    logger.info(f"Preview = {preview}")
