"""WI-5000 と gRPC の接続設定。"""

import codecs
from math import isfinite
from pathlib import Path
from typing import Optional, Union

try:
    import yaml
except ImportError:
    yaml = None


class Config:
    """機器接続、FTP、gRPC、ログの設定を保持する。

    Args:
        yaml_path: 起動時に読む YAML ファイル。省略時はクラスの既定値を使う。
            FORMAT_FILE と SERVER_LOG_DIR の相対パスは YAML の親から解決する。

    Raises:
        ImportError: YAML を指定したが PyYAML がない場合。
        ValueError: 未知のキー、無効な値、または YAML の構文エラー。

    生成したインスタンスを config に渡すと、ファイルで省略した項目も含め、
    対応する設定全体が直接引数より優先される。ファイルの変更は再生成時に反映する。
    """

    # SERVER_HOST は装置 PC の待受先、SERVER_IP は利用 PC から見た接続先。
    SERVER_HOST = "127.0.0.1"
    SERVER_IP = "127.0.0.1"
    SERVER_PORT = 50051
    TIMEOUT: Optional[float] = None
    WI_IP = "192.168.10.20"
    WI_PORT = 8500
    WI_TIMEOUT = 5.0
    WI_DELIMITER = "CR"
    # FTP_* は WI からファイルを取得する設定、RECEIVER_* は WI からの転送を受ける設定。
    FTP_PORT = 21
    FTP_USER = "anonymous"
    FTP_PASSWORD = ""
    FTP_ENCODING = "cp932"
    RECEIVER_IP: Optional[str] = None
    RECEIVER_PORT = 2121
    RECEIVER_USER: Optional[str] = None
    RECEIVER_PASSWORD: Optional[str] = None
    FORMAT_FILE: Optional[Path] = None
    LOGGER_LEVEL = "info"
    SERVER_LOG_DIR: Optional[Path] = None
    SERVER_LOGGER_NAME = "wi5000_server"
    CLIENT_LOGGER_NAME = "wi5000_client"

    def __init__(self, yaml_path: Optional[Union[str, Path]] = None):
        if yaml_path is None:
            return
        if yaml is None:
            raise ImportError("YAML 設定には PyYAML が必要です。")
        path = Path(yaml_path).expanduser().resolve()
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            raise ValueError(f"YAML の構文を確認してください。{path}") from None
        if not isinstance(data, dict):
            raise ValueError("設定は YAML のマッピングで指定してください。")
        for key, value in data.items():
            if not isinstance(key, str) or not key.isupper() or key not in vars(Config):
                raise ValueError(f"不明な設定項目: {key}")
            if key.endswith("_PORT"):
                if type(value) is not int or not 1 <= value <= 65535:
                    raise ValueError(f"{key} は 1～65535 の整数で指定してください。")
            elif key in ("TIMEOUT", "SERVER_LOG_DIR") and value is None:
                pass
            elif key in ("TIMEOUT", "WI_TIMEOUT"):
                if type(value) not in (int, float) or not isfinite(value) or value <= 0:
                    raise ValueError(f"{key} は正の秒数で指定してください。")
            elif not isinstance(value, str) or (
                key not in ("RECEIVER_PASSWORD", "FTP_PASSWORD") and not value.strip()
            ):
                raise ValueError(f"{key} の文字列を確認してください。")
            elif key == "WI_DELIMITER" and value not in ("CR", "CRLF"):
                raise ValueError("WI_DELIMITER は CR または CRLF です。")
            elif key == "FTP_ENCODING":
                try:
                    codecs.lookup(value)
                except LookupError as exc:
                    raise ValueError("FTP_ENCODING が不正です。") from exc
            elif key in ("FORMAT_FILE", "SERVER_LOG_DIR"):
                # 起動ディレクトリが異なる場合も、同じ YAML から同じ設定やログを参照する。
                value = (path.parent / Path(value).expanduser()).resolve()
            elif key == "LOGGER_LEVEL" and value.upper() not in (
                "DEBUG",
                "INFO",
                "WARNING",
                "ERROR",
                "CRITICAL",
            ):
                raise ValueError("LOGGER_LEVEL が不正です。")
            setattr(self, key, value)

    @property
    def delimiter(self) -> bytes:
        """無手順通信の行終端をドライバー用のバイト列に変換する。"""
        if self.WI_DELIMITER == "CRLF":
            return b"\r\n"
        return b"\r"

    @classmethod
    def load_yaml(cls, yaml_path: Union[str, Path]) -> None:
        """指定した項目だけをプロセス共通の既定値に変更する。"""
        config = cls(yaml_path)
        for key, value in vars(config).items():
            setattr(cls, key, value)
