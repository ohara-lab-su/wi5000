"""全トリガー入力を禁止または再許可する。測定トリガーは発行しない。"""

import logging

from wi5000 import WI5000Driver


def _main() -> None:
    # False で全入力禁止、True で再許可。None のままでは送信しない。
    enabled = None
    if enabled is None:
        print("操作未選択のため、トリガー入力は変更しません。")
        return

    logging.basicConfig(level=logging.INFO)
    wi = WI5000Driver(local_ip="192.168.10.30")
    try:
        wi.connect()
        wi.set_trigger_enabled(enabled)
        if not enabled:
            print("全トリガー入力を禁止しました。受付済みの測定は継続します。")
        else:
            print("全トリガー入力を再許可しました。")
    finally:
        wi.close()


if __name__ == "__main__":
    _main()
