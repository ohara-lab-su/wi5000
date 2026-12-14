"""本体の FTP ディレクトリを匿名で一覧表示する。"""

from wi5000 import WI5000FTPClient


def _main() -> None:
    directory = "/SD2/"
    client = WI5000FTPClient("192.168.10.20", 21, local_ip="192.168.10.30")
    try:
        client.connect()
        for name in client.list_files(directory):
            print(name)
    finally:
        client.close()


if __name__ == "__main__":
    _main()
