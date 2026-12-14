"""通常撮像・外部 Ethernet トリガーで1回測定し、結果行と任意の画像を受け取る。"""

import logging

from ftp.server import FTP_PASSWORD, FTP_PORT, FTP_USER
from wi5000 import WI5000Ctrl

try:
    from pycomm3 import CIPDriver
except ImportError:
    CIPDriver = None


def _main() -> None:
    host = "192.168.10.20"
    condition = None  # 実行条件番号。None なら変更しない
    delay_ms = None  # 撮像遅延。None なら変更しない
    expected_count = None  # 次の測定回数が分かる場合は整数で指定
    check_status = False  # EtherNet/IP を使用する場合は True
    save_dir = None  # 画像も受信する場合は PC 側の既存フォルダーを指定

    if check_status and CIPDriver is None:
        raise SystemExit("状態確認には pycomm3 が必要です")
    logging.basicConfig(level=logging.INFO)
    wi = WI5000Ctrl(host=host, local_ip="192.168.10.30", timeout=30.0)
    cip = None
    try:
        if save_dir is not None:
            wi.start_ftp_server(save_dir, FTP_USER, FTP_PASSWORD, port=FTP_PORT)
        if check_status:
            cip = CIPDriver(host)
            if not cip.open():
                raise ConnectionError("EtherNet/IP 接続失敗")
        wi.connect()
        if wi.get_mode() == 0:
            wi.run_mode()
        card, program, current = wi.configure_measurement(
            condition=condition,
            delay_ms=delay_ms,
        )
        print(f"SD{card} No.{program:03d} 実行条件番号 {current}")
        wi.start_measurement(cip)
        print("TG 受付成功")
        if cip is not None:
            try:
                print(f"受付後 {wi.get_measurement_status(cip)}")
            except Exception as exc:
                # 状態照会が失敗しても、受付済みの測定の結果は受信する。
                logging.error(f"Status read failed: {exc}")

        count, text = wi.wait_for_measurement(expected_count, timeout=30.0)
        print(f"測定結果受信 {text}")
        if save_dir is not None:
            height, contrast = wi.receive_images(count, timeout=30.0)
            print(f"高さ画像 {height}")
            print(f"コントラスト画像 {contrast}")
        if cip is not None:
            print(f"結果受信後 {wi.get_measurement_status(cip)}")
    finally:
        try:
            wi.close()
        finally:
            if cip is not None:
                cip.close()


if __name__ == "__main__":
    _main()
