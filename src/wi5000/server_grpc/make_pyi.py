"""grpc_frame で同期・非同期クライアントと DeviceProxy の補完用スタブを生成する。"""

from pathlib import Path

import grpc_frame
from grpc_frame.make_pyi import generate_client_pyi
from grpc_frame.make_pyi_device_proxy import make_pyi_device_proxy

from wi5000.server_grpc import (
    AsyncWI5000GrpcClient,
    WI5000GrpcClient,
    _ALIASES,
    _DEVICE_NAME,
    __all__,
)


def main() -> None:
    """両クライアントと機器別 DeviceProxy の型宣言を生成する。"""
    directory = Path(__file__).resolve().parent
    for client_cls, async_mode in (
        (WI5000GrpcClient, False),
        (AsyncWI5000GrpcClient, True),
    ):
        module = client_cls.__module__.split(".")[-1]
        client = directory / f"{module}.pyi"
        generate_client_pyi(
            client_py=directory / f"{module}.py",
            client_class=client_cls.__name__,
            ctrl_py=directory.parent / "wi5000_ctrl.py",
            ctrl_class="WI5000Ctrl",
            base_py=Path(grpc_frame.__file__).parent / "grpc_client.py",
            base_class="GrpcClient",
            ctrl_async=async_mode,
            out_path=client,
        )
        # Frame の既定 import に pathlib の型は含まれない。
        text = client.read_text(encoding="utf-8")
        text = text.replace("_Limits", "List[Tuple[int, int, float, float]]")
        text = text.replace(
            f"class {client_cls.__name__}:",
            f"class {client_cls.__name__}:\n    RUN_MODE: str\n    SETUP_MODE: str",
        )
        if async_mode:
            # GrpcClient.close と同名の機器操作は Describe で非同期に結合される。
            text = text.replace("    def close(", "    async def close(")
        client.write_text(
            f"from pathlib import Path\nfrom ..config import Config\n{text}\n",
            encoding="utf-8",
        )

    factory = directory / "__init__.pyi"
    make_pyi_device_proxy(
        filename=str(factory),
        import_lines=[
            "from .async_client import AsyncWI5000GrpcClient as AsyncWI5000GrpcClient",
            "from .sync_client import WI5000GrpcClient as WI5000GrpcClient",
            "from .server import wi5000_grpc_server as wi5000_grpc_server",
        ],
        device_class=_DEVICE_NAME,
        sync_client_class_name=WI5000GrpcClient.__name__,
        async_client_class_name=AsyncWI5000GrpcClient.__name__,
        aliases=_ALIASES,
        all_names=__all__,
    )
    # 0.5.11 / 0.5.21 の末尾の汎用宣言にもスタブでは overload が必要。
    text = factory.read_text(encoding="utf-8")
    text = text.replace("\n\ndef DeviceProxy(", "\n\n@overload\ndef DeviceProxy(")
    factory.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
