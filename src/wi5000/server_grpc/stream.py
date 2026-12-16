"""直前の画像行列と保存済みファイルを別々に分割転送する。"""

import json
import logging
import re
from pathlib import Path
from typing import Any, Optional


class WI5000ResultStream:
    """装置側で確定した測定だけを取得する。"""

    def __init__(
        self,
        save_dir,
        *,
        ctrl=None,
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
    ):
        if logger is None:
            if log_level is None:
                log_level = "INFO"
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._ctrl = ctrl
        self._root = Path(save_dir).resolve()

    def get_last_measurement(self):
        """先に同一回の結果を確保し、測定情報と画素を順に送る。"""
        self._logger.info("== WI5000ResultStream.get_last_measurement()")
        total = 0
        try:
            result = self._ctrl.get_last_measurement()
            images = result.pop("images")
            number = result["measurement_number"]
            # 受信側が画像の順序と過不足を検証できるよう、画素を送る前に全画像名を通知する。
            result["image_names"] = list(images)
            self._logger.info(
                f"Sending measurement={number}, passed={result['result']}, images={len(images)}",
            )
            yield result
            for name, image in images.items():
                self._logger.info(
                    f"Sending image={name!r}, measurement={number}, shape={image.shape}, "
                    f"dtype={image.dtype.str}, bytes={image.nbytes}",
                )
                yield {"name": name, "shape": image.shape, "dtype": image.dtype.str}
                data = memoryview(image).cast("B")
                for offset in range(0, len(data), 256 * 1024):
                    chunk = data[offset : offset + 256 * 1024]
                    total += len(chunk)
                    yield bytes(chunk)
        except GeneratorExit:
            self._logger.warning(
                f"Image stream interrupted, measurement={number}, bytes={total}"
            )
            raise
        except Exception as exc:
            self._logger.error(f"WI5000ResultStream.get_last_measurement failed: {exc}")
            raise
        self._logger.info(f"Image stream finished, measurement={number}, bytes={total}")

    def get_images(self, run: str):
        """同じ回の JSON、全 BMP、任意の FTP 原本とログを順に返す。"""
        if not re.fullmatch(r"[0-9]{8}_[0-9]{6}_[0-9]{6}", run):
            raise ValueError("Invalid measurement directory")
        self._logger.info(f"== WI5000ResultStream.get_images(run={run})")
        folder = self._root / run
        record = folder / "measurement.json"
        if folder.is_symlink() or record.is_symlink():
            raise ValueError("Invalid measurement path")
        result = json.loads(record.read_text(encoding="utf-8"))
        if "image_paths" in result:
            images = result["image_paths"].values()
        else:
            images = [result["height_path"], result["contrast_path"]]
        paths = [record]
        paths.extend(folder / Path(path).name for path in images)
        if result.get("ftp_file"):
            paths.append(folder / Path(result["ftp_file"]).name)
        if (folder / "run.log").is_file():
            paths.append(folder / "run.log")
        yield from self._files(paths, run)

    def ftp_file(self, folder: str, name: str):
        """単独 FTP 操作で受け取った1件だけを転送する。"""
        root = self._root / "ftp"
        if not re.fullmatch(r"[a-f0-9]{32}", folder) or root.is_symlink():
            raise ValueError("Invalid FTP directory")
        if Path(name).name != name or (root / folder).is_symlink():
            raise ValueError("Invalid FTP file")
        self._logger.info(
            f"== WI5000ResultStream.ftp_file(folder={folder}, name={name!r})"
        )
        yield from self._files([root / folder / name], folder)

    def _files(self, paths, folder):
        total = 0
        try:
            for path in paths:
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"Invalid measurement file: {path.name!r}")
                size = path.stat().st_size
                self._logger.info(
                    f"Sending file={path.name!r}, folder={folder}, bytes={size}"
                )
                # ファイルごとのバイト数を先に送り、受信側で分割データの境界を判別できるようにする。
                yield {"name": path.name, "size": size}
                source = path.open("rb")
                try:
                    while True:
                        chunk = source.read(256 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        yield chunk
                finally:
                    source.close()
        except GeneratorExit:
            self._logger.warning(
                f"File stream interrupted, folder={folder}, bytes={total}"
            )
            raise
        except Exception as exc:
            self._logger.error(
                f"File stream failed, folder={folder}, bytes={total}: {exc}"
            )
            raise
        self._logger.info(
            f"File stream finished, folder={folder}, files={len(paths)}, bytes={total}",
        )
