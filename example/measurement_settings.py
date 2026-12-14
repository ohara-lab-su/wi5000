"""運転中の測定条件を照会し、指定した項目だけを変更する。"""

import logging

from wi5000 import WI5000Ctrl


def _main() -> None:
    condition = None  # 実行条件番号 0～99
    delay_ms = None  # 通常撮像の遅延 0～999 ms
    logging.basicConfig(level=logging.INFO)
    wi = WI5000Ctrl(local_ip="192.168.10.30")
    try:
        wi.connect()
        card, program, current = wi.configure_measurement(
            condition=condition,
            delay_ms=delay_ms,
        )
        print(f"SD{card} No.{program:03d} 実行条件番号 {current}")
    finally:
        wi.close()


if __name__ == "__main__":
    _main()
