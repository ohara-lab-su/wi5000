"""WI-5000 に接続し、エコーと動作モードを確認する。"""

import logging

from wi5000 import WI5000Driver, WI5000Error


def _main() -> None:
    logging.basicConfig(level=logging.INFO)
    wi = WI5000Driver(
        host="192.168.10.20",
        port=8500,
        local_ip="192.168.10.30",
        delimiter=b"\r",
    )
    try:
        wi.connect()
        print(f"EC: {wi.echo()}")
        print(f"RM: {wi.get_mode()} (0=設定, 1=運転)")
    except (OSError, WI5000Error, ValueError) as exc:
        raise SystemExit(f"通信試験失敗: {exc}") from exc
    finally:
        wi.close()


if __name__ == "__main__":
    _main()
