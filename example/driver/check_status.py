"""EtherNet/IP で WI-5000 の状態信号を1回読み取る。"""

from wi5000 import WI5000Driver

try:
    from pycomm3 import CIPDriver
except ImportError:
    CIPDriver = None


def _main() -> None:
    if CIPDriver is None:
        raise SystemExit("状態確認には pycomm3 が必要です")
    host = "192.168.10.20"
    wi = WI5000Driver(host=host)
    cip = CIPDriver(host)
    try:
        if not cip.open():
            raise ConnectionError("EtherNet/IP 接続失敗")
        status = wi.get_measurement_status(cip)
        print(f"運転モード RUN={status['run']}")
        print(f"入力受付可能 READY={status['ready']}")
        print(f"撮像中 EXPOSURE_BUSY={status['exposure_busy']}")
        print(f"測定処理またはコマンド処理中 BUSY={status['busy']}")
    finally:
        cip.close()


if __name__ == "__main__":
    _main()
