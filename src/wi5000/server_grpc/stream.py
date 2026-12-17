"""直前の画像行列と保存済みファイルを別々に分割転送する。"""

import filecmp
import json
import logging
import os
import re
from math import prod
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from typing import Any, Optional

import numpy as np

from ..wi5000_ctrl import WI5000Ctrl


class WI5000ResultStream:
    """装置側で確定した測定の送信と、利用 PC 側の受信・検証を扱う。"""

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

    # 利用 PC 側の受信処理。StreamCall の公開対象は送信用の操作だけ。
    @staticmethod
    def _receive_images(stream_call, logger):
        """直前の測定情報と画像行列を同じストリームから復元する。"""
        chunks = stream_call("get_last_measurement")
        try:
            result = next(chunks, None)
            if (
                not isinstance(result, dict)
                or type(result.get("measurement_number")) is not int
                or type(result.get("result")) is not bool
                or not isinstance(result.get("measurements"), dict)
            ):
                raise ValueError("Invalid measurement metadata")
            names = result.pop("image_names", None)
            if not isinstance(names, list) or not names:
                raise ValueError("Missing image names")
            images = {}
            for name in names:
                if not isinstance(name, str) or not name or name in images:
                    raise ValueError("Invalid image name")
                header = next(chunks, None)
                if not isinstance(header, dict) or header.get("name") != name:
                    raise ValueError(f"Missing image: {name}")
                shape = tuple(header["shape"])
                if (
                    header["dtype"] != "|u1"
                    or len(shape) not in (2, 3)
                    or (len(shape) == 3 and shape[2] not in (3, 4))
                    or any(type(n) is not int or n <= 0 for n in shape)
                ):
                    raise ValueError(f"Invalid image format: {name}")
                # 検証済みの uint8 は1要素1バイト。形状から今回の画像の終端を求める。
                size = prod(shape)
                data = bytearray()
                while len(data) < size:
                    chunk = next(chunks, None)
                    if not isinstance(chunk, bytes) or not chunk:
                        raise ValueError(f"Incomplete image: {name}")
                    data.extend(chunk)
                if len(data) != size:
                    raise ValueError(f"Invalid image size: {name}")
                images[name] = np.frombuffer(data, dtype=np.uint8).reshape(shape)
            if next(chunks, None) is not None:
                raise ValueError("Unexpected image data")
            result["images"] = images
            logger.info(f"Received {len(images)} images")
            return result
        finally:
            chunks.close()

    @staticmethod
    def _save_ftp(stream_call, reference, folder_path, destination=None):
        """装置 PC の FTP ファイルを検証して利用 PC に保存する。"""
        folder, name = reference
        if (
            not name
            or name in (".", "..")
            or Path(name).name != name
            or PureWindowsPath(name).name != name
            or ":" in name
        ):
            raise ValueError("Invalid FTP filename")
        if destination is None:
            destination = folder_path / name
        staging = TemporaryDirectory(dir=destination.parent)
        try:
            pending = Path(staging.name)
            WI5000ResultStream._receive_files(
                pending,
                stream_call("ftp_file", folder, name),
            )
            files = list(pending.iterdir())
            if len(files) != 1 or files[0].name != name:
                raise ValueError("Unexpected FTP file")
            os.link(files[0], destination)
            return destination
        finally:
            staging.cleanup()

    @staticmethod
    def _receive_measurement(stream_call, logger, root: Path, run: str):
        """指定した測定回の全ファイルを検証し、利用 PC の保存先を確定する。"""
        if not re.fullmatch(r"[0-9]{8}_[0-9]{6}_[0-9]{6}", run):
            raise ValueError("Invalid measurement directory")
        folder = root / run
        root.mkdir(parents=True, exist_ok=True)
        logger.info(f"Receiving measurement {run} in {root}")
        # 不完全な転送を最新の測定記録として公開しないよう、検証までは一時領域に置く。
        staging = TemporaryDirectory(dir=root)
        try:
            pending = Path(staging.name) / run
            pending.mkdir()
            WI5000ResultStream._receive_files(pending, stream_call("get_images", run))
            result = WI5000Ctrl._get_measurement_results_load(staging.name)
            # 非同期版の公開操作へ再入せず、受信済みファイルをその場で確認する。
            paths = WI5000Ctrl._get_images_saved(result)
            if not paths or any(not path.stat().st_size for path in paths):
                raise ValueError("Missing measurement image")
            if (
                result.get("ftp_file")
                and not (pending / Path(result["ftp_file"]).name).is_file()
            ):
                raise ValueError("Missing FTP record")
            # 装置 PC や一時領域のパスを残さず、利用 PC で確定する保存先を記録する。
            result.update(
                WI5000Ctrl._image_paths(
                    list(result["image_paths"]),
                    [folder / path.name for path in paths],
                ),
            )
            (pending / "measurement.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            if folder.exists():
                # 同一回の再表示では利用者が作った preview.png も保持する。
                for path in pending.iterdir():
                    existing = folder / path.name
                    if (
                        folder.is_symlink()
                        or existing.is_symlink()
                        or not existing.is_file()
                        or not filecmp.cmp(path, existing, shallow=False)
                    ):
                        raise FileExistsError(folder)
            else:
                pending.rename(folder)
            logger.info(f"Saved measurement in {folder}")
            return result
        except Exception as exc:
            logger.error(f"Measurement transfer failed for {run}: {exc}")
            raise
        finally:
            staging.cleanup()

    @staticmethod
    def _receive_files(pending: Path, chunks) -> None:
        """各ファイルの宣言サイズまで受け取り、途中で切れたら中止する。"""
        try:
            for header in chunks:
                name = header["name"]
                if (
                    name in ("", ".", "..")
                    or Path(name).name != name
                    or PureWindowsPath(name).name != name
                    or ":" in name
                ):
                    raise ValueError("Invalid measurement filename")
                remaining = header["size"]
                if type(remaining) is not int or remaining < 0:
                    raise ValueError("Invalid measurement size")
                target = (pending / name).open("xb")
                try:
                    while remaining > 0:
                        data = next(chunks, None)
                        if (
                            not isinstance(data, bytes)
                            or not data
                            or len(data) > remaining
                        ):
                            raise ValueError(f"Incomplete transfer: {name}")
                        target.write(data)
                        remaining -= len(data)
                finally:
                    target.close()
        finally:
            chunks.close()
