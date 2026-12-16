"""WI-5000 の SD カードを FTP で読み取る（96M16364、8-4）。"""

import logging
from ftplib import FTP, all_errors
from pathlib import Path
from typing import Any, List, Optional, Union


class WI5000FTPClient:
    """本体が公開しているファイルを取得する。保存先は取得時に指定する。

    パスは本体上の FTP パスを指定する。日本語ファイル名は既定で
    CP932 として扱う。FTP は暗号化されないため、隔離した機器用 LAN で使う。
    """

    def __init__(
        self,
        host: str = "192.168.10.20",
        port: int = 21,
        *,
        local_ip: Optional[str] = None,
        timeout: float = 30.0,
        encoding: str = "cp932",
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
    ):
        if logger is None:
            if log_level is None:
                log_level = "INFO"
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        self._host = host
        self._port = port
        self._timeout = timeout
        self._encoding = encoding
        self._source = None
        if local_ip is not None:
            self._source = (local_ip, 0)
        self._ftp: Optional[FTP] = None

    def connect(self, user: str = "anonymous", password: str = "") -> None:
        """本体にログインする。匿名アクセスには本体側の許可が必要。"""
        self._logger.info(
            f"== WI5000FTPClient.connect(host={self._host}, port={self._port})"
        )
        if self._ftp is not None:
            raise RuntimeError("Already connected")
        ftp = FTP(encoding=self._encoding)
        try:
            ftp.connect(
                self._host,
                self._port,
                timeout=self._timeout,
                source_address=self._source,
            )
            ftp.login(user, password)
        except all_errors + (ValueError,) as exc:
            ftp.close()
            # ログインの応答本文には認証情報が含まれる場合がある。
            self._logger.error(f"WI5000FTPClient.connect failed: {type(exc).__name__}")
            raise
        self._ftp = ftp
        self._logger.info("FTP connected")

    def list_files(self, directory: str = "") -> List[str]:
        """指定先の名前一覧を返す。省略時はログイン先。フォルダー名も含む。"""
        self._logger.info(f"== WI5000FTPClient.list_files(directory={directory!r})")
        if self._ftp is None:
            raise RuntimeError("Call connect() first")
        try:
            return self._ftp.nlst(directory)
        except all_errors + (ValueError,) as exc:
            self._logger.error(f"WI5000FTPClient.list_files failed: {exc}")
            self.close()
            raise

    def download_file(
        self,
        remote_path: str,
        save_path: Union[str, Path],
    ) -> Path:
        """本体のファイルを指定したローカルファイルに保存し、そのパスを返す。

        保存先の親フォルダーは既存のものを指定する。同名ファイルは上書きしない。
        """
        self._logger.info(
            f"== WI5000FTPClient.download_file(remote_path={remote_path!r}, save_path={save_path})"
        )
        if self._ftp is None:
            raise RuntimeError("Call connect() first")
        path = Path(save_path)
        # 既存ファイルを保護するため、新規作成に成功した場合だけ失敗時の削除対象にする。
        output = path.open("xb")
        try:
            try:
                self._ftp.retrbinary(f"RETR {remote_path}", output.write)
            finally:
                output.close()
        except Exception as exc:
            self._logger.error(f"WI5000FTPClient.download_file failed: {exc}")
            self.close()
            path.unlink(missing_ok=True)
            raise
        self._logger.info(f"Saved {path}")
        return path

    def close(self) -> None:
        """本体への FTP 接続を閉じる。"""
        self._logger.info("== WI5000FTPClient.close()")
        if self._ftp is not None:
            ftp = self._ftp
            self._ftp = None
            ftp.close()
