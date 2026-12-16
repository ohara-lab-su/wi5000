"""WI-5000 から結果と画像を受け取るパッシブ FTP（96M16364、6-13、6-14、8-3）。"""

import codecs
import logging
import posixpath
import re
import socket
from collections import deque
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic
from typing import Any, Dict, List, Optional, Tuple, Union

from .wi5000_format import WI5000Format


class WI5000FTPServer:
    """指定した WI から受信したファイルを start で指定したフォルダーに保存する。

    Args:
        local_ip: 待ち受ける PC の IPv4 アドレス。
        user: 本体の FTP 接続先設定と一致するユーザー名。
        password: 本体に設定したパスワード。空文字列ならユーザー名のみで
            ログインを許可する。隔離した機器用 LAN で使用する。
        host: 接続を許可する WI の IPv4 アドレス。
        port: 制御ポート。本体側のポート設定に合わせる。
        timeout: 接続中の無通信タイムアウト（秒）。
        encoding: ファイル名と制御コマンドの文字コード。
        max_bytes: 1 ファイルの上限（バイト）。超過時は転送を拒否する。
        logger: XLogger または標準 logging 互換のロガー。
        log_level: ロガー未指定時の標準 logging のレベル。

    同時接続は1台。PASV/EPSV と STOR による送信専用。
    FTP 上のフォルダーは仮想パス。保存にはファイル名だけを使い、上書きしない。
    """

    def __init__(
        self,
        local_ip: str,
        user: str,
        password: str,
        *,
        host: str = "192.168.10.20",
        port: int = 21,
        timeout: float = 30.0,
        encoding: str = "cp932",
        max_bytes: int = 16 * 1024 * 1024,
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
    ):
        if not user or not isinstance(password, str):
            raise ValueError("FTP user and a string password are required")
        if timeout <= 0 or max_bytes < 1:
            raise ValueError("Timeout and transfer limits must be positive")
        if logger is None:
            if log_level is None:
                log_level = "INFO"
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._address = (local_ip, port)
        self._host = host
        self._user = user
        self._password = password
        self._timeout = timeout
        self._encoding = encoding
        self._max_bytes = max_bytes
        self._files = Queue()
        self._pending = deque()
        self._stop = Event()
        self._thread: Optional[Thread] = None
        self._control: Optional[socket.socket] = None
        self._data: Optional[socket.socket] = None

    def start(self, save_dir: Union[str, Path]) -> int:
        """指定の既存フォルダーへ保存を開始し、制御ポート番号を返す。"""
        self._logger.info(f"== WI5000FTPServer.start(address={self._address})")
        if self._thread is not None:
            raise RuntimeError("Already started")
        self._save_dir = Path(save_dir).resolve(strict=True)
        if not self._save_dir.is_dir():
            raise NotADirectoryError(save_dir)
        listener = socket.create_server(self._address)
        try:
            listener.settimeout(0.25)
            port = listener.getsockname()[1]
            self._stop.clear()
            thread = Thread(target=self._serve, args=(listener,), daemon=True)
            thread.start()
        except Exception:
            listener.close()
            raise
        self._thread = thread
        self._logger.info(f"FTP receiver listening on port {port}")
        return port

    def receive_file(self, timeout: Optional[float] = None) -> Path:
        """保存済みファイルの絶対パスを受信順に1件返す。待ち時間は秒、None は無期限。

        時間内に届かなければ TimeoutError。受信待ちの終了は測定を停止しない。
        """
        self._logger.debug("== WI5000FTPServer.receive_file()")
        if self._pending:
            return self._pending.popleft()
        try:
            return self._files.get(timeout=timeout)
        except Empty as exc:
            raise TimeoutError("No completed FTP transfer") from exc

    @staticmethod
    def validate_result_file(spec: Dict[str, Any]) -> None:
        """FTP の結果ファイルの文字コード、ヘッダー、対象名を測定前に確認する。"""
        codecs.lookup(spec.setdefault("encoding", "cp932"))
        if not isinstance(spec.setdefault("header", False), bool):
            raise ValueError("ftp.header must be boolean")
        if (
            not isinstance(spec.setdefault("filename", "*"), str)
            or not spec["filename"]
        ):
            raise ValueError("Missing FTP filename pattern")

    def get_measurement_data(
        self,
        spec: Dict[str, Any],
        layout: WI5000Format,
        number: int,
        deadline: float,
        *,
        parse: bool,
    ) -> Tuple[str, str, Dict[str, Any]]:
        """転送完了した結果ファイルを取得する。採用時は測定番号で行を照合する。"""
        self._logger.info(f"== WI5000FTPServer.get_measurement_data(number={number})")
        while True:
            path = self.receive_file(timeout=max(0, deadline - monotonic()))
            # 結果ファイルの指定がワイルドカードでも、画像をテキストとして読まない。
            if path.suffix.lower() == ".bmp" or not path.match(spec["filename"]):
                continue
            if not parse:
                return path.name, "", {}
            rows = path.read_text(encoding=spec["encoding"]).splitlines()
            if spec["header"]:
                rows = rows[1:]
            matches = []
            for row in rows:
                if not row.strip():
                    continue
                values = layout.parse(row, number)
                if values is not None:
                    matches.append((row, values))
            # 複数行のファイルでは、画像と対応する候補を1行に絞れた場合だけ採用する。
            if len(matches) > 1:
                raise ValueError("Ambiguous FTP results for one trigger")
            if matches:
                row, values = matches[0]
                return path.name, row, values

    # 96M16364、6-14。複数回撮像では画像種別の後に撮像回が付く。
    IMAGE_NAME = re.compile(
        r"([0-9]{6}_[0-9]{6})_([0-9]{10})_IMG_"
        r"((?:HEIGHT|CONTRAST)(?:_[0-9]+)?)_(OK|NG)\.bmp",
        re.IGNORECASE,
    )

    @staticmethod
    def validate_image_names(names: List[str]) -> None:
        """自動命名の画像名を検査する。

        HEIGHT、CONTRAST または末尾に撮像回の数字を付けた HEIGHT_1 などを使う。
        空のリスト、重複、形式の異なる名前は ValueError とする。
        """
        if not isinstance(names, list) or not names:
            raise ValueError("image_names must be a non-empty list")
        for name in names:
            if not isinstance(name, str) or not re.fullmatch(
                r"(HEIGHT|CONTRAST)(_[0-9]+)?",
                name,
            ):
                raise ValueError(f"Invalid image name: {name}")
        if len(set(names)) != len(names):
            raise ValueError("Duplicate image name")

    def get_images(
        self,
        measurement_number: Optional[int] = None,
        timeout: float = 30.0,
        *,
        image_names: Optional[List[str]] = None,
    ) -> Tuple[Path, ...]:
        """同じ日時・測定番号・判定の画像を指定順に返す。

        image_names 省略時は HEIGHT、CONTRAST の順。指定時は全項目が揃うまで
        timeout 秒待ち、保存先を Path のタプルで返す。
        画像以外と別の測定の通知は保持し、タイムアウト時も通知を戻す。
        受信メソッドは単一の呼び出し元から逐次使用する。
        """
        self._logger.info("== WI5000FTPServer.get_images()")
        if measurement_number is not None:
            if type(measurement_number) is not int or measurement_number < 1:
                raise ValueError("Expected a positive measurement number")
        if image_names is None:
            image_names = ["HEIGHT", "CONTRAST"]
        self.validate_image_names(image_names)
        deadline = monotonic() + timeout
        received = []
        groups = {}
        try:
            while True:
                path = self.receive_file(max(0.0, deadline - monotonic()))
                received.append(path)
                match = self.IMAGE_NAME.fullmatch(path.name)
                if match and (
                    measurement_number is None or int(match[2]) == measurement_number
                ):
                    stamp, number, name, verdict = match.groups()
                    # 到着順が前後しても、別の測定や異なる判定の画像を組み合わせない。
                    group = groups.setdefault((stamp, number, verdict.upper()), {})
                    name = name.upper()
                    if name not in image_names or name in group:
                        raise ValueError(f"Unexpected image: {path.name}")
                    group[name] = path
                    if len(group) == len(image_names):
                        # 呼び出し側が画像名とパスを対応付けられるよう、設定順に並べ直す。
                        paths = tuple(group[key] for key in image_names)
                        for item in paths:
                            received.remove(item)
                        return paths
                if monotonic() >= deadline and timeout > 0:
                    raise TimeoutError(f"Incomplete images for {measurement_number}")
        finally:
            # 画像より先に届いた結果ファイルなどを元の順で戻す。extendleft は順序を反転する。
            self._pending.extendleft(reversed(received))

    def stop(self) -> None:
        """受信を終了する。転送途中のデータは破棄し、受信済みのデータは保持する。"""
        self._logger.info("== WI5000FTPServer.stop()")
        if self._thread is None:
            return
        self._stop.set()
        for sock in (self._control, self._data):
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        self._thread.join()
        self._thread = None

    def _serve(self, listener: socket.socket) -> None:
        try:
            while not self._stop.is_set():
                try:
                    control, peer = listener.accept()
                except socket.timeout:
                    continue
                self._control = control
                try:
                    if peer[0] == self._host and not self._stop.is_set():
                        self._logger.info(
                            f"WI5000FTPServer._serve connected from {peer}"
                        )
                        control.settimeout(self._timeout)
                        self._session(control)
                except (OSError, UnicodeError) as exc:
                    if not self._stop.is_set():
                        self._logger.warning(f"FTP session failed: {exc}")
                finally:
                    control.close()
                    self._control = None
        finally:
            listener.close()

    def _session(self, control: socket.socket) -> None:
        def reply(message: str) -> None:
            control.sendall(f"{message}\r\n".encode(self._encoding))

        user_ok = False
        logged_in = False
        directory = "/"
        passive = None
        stream = control.makefile("rb")
        try:
            reply("220 WI FTP receiver")
            while not self._stop.is_set():
                line = stream.readline(4097)
                if not line or len(line) > 4096 or not line.endswith(b"\n"):
                    break
                command, _, arg = (
                    line.rstrip(b"\r\n").decode(self._encoding).partition(" ")
                )
                command = command.upper()
                if command == "QUIT":
                    reply("221 Goodbye")
                    break
                if command == "USER":
                    user_ok = arg == self._user
                    logged_in = user_ok and self._password == ""
                    if logged_in:
                        reply("230 Logged in")
                    else:
                        reply("331 Password required")
                elif command == "PASS":
                    logged_in = user_ok and arg == self._password
                    if not logged_in:
                        self._logger.warning("WI5000FTPServer._session login failed")
                        reply("530 Login incorrect")
                        break
                    reply("230 Logged in")
                elif not logged_in:
                    reply("530 Login required")
                elif command == "SYST":
                    reply("215 UNIX Type: L8")
                elif command in ("TYPE", "NOOP", "MODE", "STRU"):
                    reply("200 OK")
                elif command == "PWD":
                    reply(f'257 "{directory}"')
                elif command in ("CWD", "CDUP", "MKD", "STOR"):
                    if command == "CDUP":
                        arg = ".."
                    if not arg or "\x00" in arg or "\r" in arg:
                        reply("501 Invalid path")
                        continue
                    path = posixpath.normpath(posixpath.join(directory, arg))
                    if command == "MKD":
                        reply(f'257 "{path}"')
                    elif command != "STOR":
                        directory = path
                        reply("250 Directory changed")
                    elif passive is None:
                        reply("425 Use PASV or EPSV first")
                    else:
                        reply("150 Opening data connection")
                        result = self._store(passive, path)
                        passive.close()
                        passive = None
                        try:
                            reply(result)
                        finally:
                            # 完了応答を送れなかった場合も、保存を完了したファイルは受信側に通知する。
                            if result.startswith("226 "):
                                name = posixpath.basename(path)
                                self._files.put_nowait(self._save_dir / name)
                elif command in ("PASV", "EPSV"):
                    if passive is not None:
                        passive.close()
                    ip = control.getsockname()[0]
                    passive = socket.create_server((ip, 0))
                    port = passive.getsockname()[1]
                    if command == "EPSV":
                        reply(f"229 Entering Extended Passive Mode (|||{port}|)")
                    else:
                        address = ip.replace(".", ",")
                        reply(
                            f"227 Entering Passive Mode ({address},{port // 256},{port % 256})",
                        )
                else:
                    reply("502 Command not supported")
        finally:
            stream.close()
            if passive is not None:
                passive.close()

    def _store(self, passive: socket.socket, path: str) -> str:
        name = posixpath.basename(path)
        if not name or name in (".", "..") or "\\" in name:
            return "553 Invalid filename"
        destination = self._save_dir / name
        passive.settimeout(self._timeout)
        self._data = passive
        try:
            if self._stop.is_set():
                return "426 Stopped"
            data, peer = passive.accept()
            self._data = data
            try:
                if peer[0] != self._host:
                    return "425 Unexpected data peer"
                data.settimeout(self._timeout)
                output = destination.open("xb")
                complete = False
                try:
                    try:
                        while not self._stop.is_set():
                            chunk = data.recv(65536)
                            if not chunk:
                                break
                            if output.tell() + len(chunk) > self._max_bytes:
                                return "552 File too large"
                            output.write(chunk)
                    finally:
                        output.close()
                    if self._stop.is_set():
                        return "426 Stopped"
                    complete = True
                finally:
                    # 中断や容量超過で残った断片が、次の同名ファイルの保存を妨げないようにする。
                    if not complete:
                        destination.unlink(missing_ok=True)
                self._logger.info(f"WI5000FTPServer._store saved {destination}")
                return "226 Transfer complete"
            finally:
                data.close()
        except FileExistsError:
            return "550 File already exists"
        except OSError as exc:
            self._logger.warning(f"FTP transfer failed: {exc}")
            return "426 Transfer failed"
        finally:
            self._data = None
