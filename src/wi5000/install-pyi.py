"""共通 DeviceProxy の WI-5000 用の戻り型を実行中の Python に登録する。"""

from device_proxy_factory.make_pyi import update_device_stub
from grpc_frame.device_proxy import get_device_proxy_entry

from wi5000.server_grpc import _ALIASES, _DEVICE_NAME


def main() -> None:
    """gRPC の登録名と別名について、同期・非同期の型情報を更新する。"""
    for name in (_DEVICE_NAME, *_ALIASES):
        update_device_stub(name, get_device_proxy_entry(name))


if __name__ == "__main__":
    main()
