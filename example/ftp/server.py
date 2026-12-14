"""WI から PC へ送られたファイルを指定件数受信する。"""

import logging
from pathlib import Path

from wi5000 import WI5000FTPServer

# 隔離した機器用 LAN での試験専用。WI の FTP 送信先にも同じ値を設定する。
FTP_USER = "wi"
FTP_PASSWORD = ""  # WI 側で空欄を登録できない場合は FTP_USER に変更する。
FTP_PORT = 2121


def _main() -> None:
    save_dir = Path(__file__).resolve().parent / "received"
    file_count = 2  # 高さ画像とコントラスト画像を送信する場合
    save_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO)
    server = WI5000FTPServer(
        "192.168.10.30",
        FTP_USER,
        FTP_PASSWORD,
        host="192.168.10.20",
        port=FTP_PORT,
    )
    try:
        server.start(save_dir)
        for _ in range(file_count):
            print(server.receive_file(timeout=60.0))
    finally:
        server.stop()


if __name__ == "__main__":
    _main()
