"""WI の保存済み画像を比較表示する。表示時のみ Matplotlib を使用する。"""

from pathlib import Path
from typing import Tuple

import matplotlib.pyplot as plt


def show_images(images: Tuple[Path, Path]) -> None:
    """高さ・コントラストの順で表示し、同じフォルダーに比較画像を保存する。"""
    height, contrast = images
    folder = height.parent
    figure, axes = plt.subplots(1, 2, figsize=(12, 5))
    try:
        for axis, path, title in (
            (axes[0], height, "Height"),
            (axes[1], contrast, "Contrast"),
        ):
            print(path)
            axis.imshow(plt.imread(path), cmap="gray", interpolation="nearest")
            axis.set_title(title)
            axis.set_axis_off()
        figure.tight_layout()
        preview = folder / "preview.png"
        if not preview.exists():
            figure.savefig(preview, dpi=150)
        plt.show()
    finally:
        plt.close(figure)
