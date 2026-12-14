"""保存済みの高さ画像とコントラスト画像を並べて表示する。"""

import matplotlib.pyplot as plt


def show_images(height_path, contrast_path, *, preview_path=None) -> None:
    """2枚の BMP を画像として表示する。高さの物理量には変換しない。"""
    height = plt.imread(height_path)
    contrast = plt.imread(contrast_path)
    figure, axes = plt.subplots(1, 2, figsize=(12, 5))
    try:
        for axis, data, title in zip(axes, (height, contrast), ("Height", "Contrast")):
            axis.imshow(data, cmap="gray", interpolation="nearest")
            axis.set_title(title)
            axis.set_axis_off()
        figure.tight_layout()
        if preview_path is not None:
            figure.savefig(preview_path, dpi=150)
        plt.show()
    finally:
        plt.close(figure)


if __name__ == "__main__":
    height_path = None
    contrast_path = None
    if height_path is None or contrast_path is None:
        raise SystemExit(
            "height_path と contrast_path に受信した BMP を指定してください",
        )
    show_images(height_path, contrast_path)
