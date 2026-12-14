"""最新回の測定結果と画像を表示する。実機には接続しない。"""

from pathlib import Path

from wi5000 import WI5000Ctrl
from plot import show_images

if __name__ == "__main__":
    wi = WI5000Ctrl()
    result = wi.get_measurement_results(Path(__file__).parent / "results")
    print("本体の累積値", result["hardware"])
    print("測定時の情報", result["metadata"])
    print("ツール測定値", result["measurements"])
    print("判定", result["judgments"])
    print("受信原文", result["result_lines"])
    show_images(wi.get_images(result=result))
