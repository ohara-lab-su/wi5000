"""WI 側の保存済みファイルを1件取得する。"""

import logging

from wi5000 import WI5000FTPClient


def _main() -> None:
    remote_path = None  # WI 側の一覧で確認したファイルの絶対パス
    save_path = None  # PC 側の新しいファイル名を含むパス
    if remote_path is None or save_path is None:
        raise SystemExit("remote_path と save_path を指定してください")
    logging.basicConfig(level=logging.INFO)
    client = WI5000FTPClient("192.168.10.20", 21, local_ip="192.168.10.30")
    try:
        client.connect()  # 本体の匿名読み取り専用 FTP
        print(client.download_file(remote_path, save_path))
    finally:
        client.close()


if __name__ == "__main__":
    _main()
