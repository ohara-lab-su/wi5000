"""WI-5000 の同期 DeviceProxy とサーバー起動関数。"""

from grpc_frame.device_proxy import DeviceProxy, register_device_proxy

from .client import WI5000GrpcClient
from .server import wi5000_grpc_server

_DEVICE_NAME = "WI5000Ctrl"
_ALIASES = ["wi5000"]

register_device_proxy(
    _DEVICE_NAME,
    sync_client_cls=WI5000GrpcClient,
    default_async_mode=False,
    aliases=_ALIASES,
)

__all__ = ["DeviceProxy", "WI5000GrpcClient", "wi5000_grpc_server"]
