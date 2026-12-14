"""実機で通常撮像を1回行い、数値出力を待たず同じ測定回の FTP 画像を表示する。"""

import logging
import re
from datetime import datetime
from pathlib import Path, PurePosixPath
from time import monotonic, sleep

from show_images import show_images
from ftp.server import FTP_PASSWORD, FTP_PORT, FTP_USER
from wi5000 import WI5000Ctrl


def _download_images(wi, folder, previous, destination):
    """本体側の指定フォルダーに新しく揃った同一測定の2枚だけを取得する。"""
    pattern = re.compile(
        r"([0-9]{6}_[0-9]{6}_[0-9]{10})_IMG_(HEIGHT|CONTRAST)_(OK|NG)\.bmp",
        re.IGNORECASE,
    )
    deadline = monotonic() + 30
    while True:
        pairs = {}
        for entry in wi.list_files(folder):
            name = PurePosixPath(entry).name
            match = pattern.fullmatch(name)
            if not match or name in previous:
                continue
            stamp, kind, verdict = match.groups()
            pair = pairs.setdefault((stamp, verdict.upper()), {})
            pair[kind.upper()] = name
        if len(pairs) > 1:
            raise ValueError("新しい測定画像が複数組あります")
        for pair in pairs.values():
            if len(pair) == 2:
                paths = []
                for kind in ("HEIGHT", "CONTRAST"):
                    name = pair[kind]
                    remote = str(PurePosixPath(folder) / name)
                    paths.append(wi.download_file(remote, destination / name))
                return paths
        if monotonic() >= deadline:
            raise TimeoutError("本体側に今回の画像が2枚揃いませんでした")
        sleep(1)


def _main() -> None:
    # None は WI から PC への FTP 送信。SD2 から取得する場合は BMP の親パスを指定。
    remote_dir = None
    save_root = Path(__file__).resolve().parent / "hardware_results"
    destination = save_root / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destination.mkdir(parents=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(destination / "run.log", encoding="utf-8"),
        ],
    )
    logging.info(f"Output directory: {destination}")
    wi = WI5000Ctrl(host="192.168.10.20", local_ip="192.168.10.30", timeout=30.0)
    try:
        wi.connect()
        if wi.get_mode() != 1:
            # 通常撮像・外部 Ethernet トリガーに設定した本体で使用する。
            wi.run_mode()
        card, program, condition = wi.configure_measurement()
        logging.info(f"RUN SD{card} No.{program:03d} condition={condition}")
        if remote_dir is None:
            wi.start_ftp_server(destination, FTP_USER, FTP_PASSWORD, port=FTP_PORT)
        else:
            previous = {PurePosixPath(p).name for p in wi.list_files(remote_dir)}

        # 受付応答は完了を保証しない。失敗時も再送しない。
        wi.start_measurement()
        logging.info("TG accepted")
        if remote_dir is None:
            height, contrast = wi.receive_images(timeout=60.0)
        else:
            height, contrast = _download_images(
                wi,
                remote_dir,
                previous,
                destination,
            )
        logging.info(f"Height: {height}")
        logging.info(f"Contrast: {contrast}")
    except Exception as exc:
        logging.error(f"Measurement test failed ({type(exc).__name__}): {exc}")
        raise
    finally:
        wi.close()
    show_images(height, contrast, preview_path=destination / "preview.png")


if __name__ == "__main__":
    _main()
