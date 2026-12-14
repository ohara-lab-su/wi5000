"""grpc_frame で同期クライアントと DeviceProxy の補完用スタブを生成する。"""

from pathlib import Path

import grpc_frame
from grpc_frame.make_pyi import generate_client_pyi
from grpc_frame.make_pyi_device_proxy import make_pyi_device_proxy

from wi5000.server_grpc import _ALIASES, _DEVICE_NAME, __all__


def main() -> None:
    """実際の公開クラスと Factory 登録名から2ファイルを再生成する。"""
    directory = Path(__file__).resolve().parent
    client = directory / "client.pyi"
    generate_client_pyi(
        client_py=directory / "client.py",
        client_class="WI5000GrpcClient",
        ctrl_py=directory.parent / "wi5000_ctrl.py",
        ctrl_class="WI5000Ctrl",
        base_py=Path(grpc_frame.__file__).parent / "grpc_client.py",
        base_class="GrpcClient",
        out_path=client,
    )
    # Frame の既定 import に pathlib の型は含まれない。
    text = client.read_text(encoding="utf-8")
    text = text.replace("_Limits", "List[Tuple[int, int, float, float]]")
    text = text.replace(
        "class WI5000GrpcClient:",
        "class WI5000GrpcClient:\n    RUN_MODE: str\n    SETUP_MODE: str",
    )
    client.write_text(
        f"from pathlib import Path\nfrom ..config import Config\n{text}\n",
        encoding="utf-8",
    )

    factory = directory / "__init__.pyi"
    make_pyi_device_proxy(
        filename=str(factory),
        import_lines=[
            "from grpc_frame.grpc_client import AsyncGrpcClient",
            "from .client import WI5000GrpcClient as WI5000GrpcClient",
            "from .server import wi5000_grpc_server as wi5000_grpc_server",
        ],
        device_class=_DEVICE_NAME,
        sync_client_class_name="WI5000GrpcClient",
        async_client_class_name="AsyncGrpcClient",
        aliases=_ALIASES,
        all_names=__all__,
    )
    # 0.5.11 / 0.5.21 の末尾の汎用宣言にもスタブでは overload が必要。
    text = factory.read_text(encoding="utf-8")
    text = text.replace("\n\ndef DeviceProxy(", "\n\n@overload\ndef DeviceProxy(")
    factory.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
