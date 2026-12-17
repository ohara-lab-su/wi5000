"""WI-5000 の同期・非同期 DeviceProxy とサーバー起動関数。"""

from grpc_frame.device_proxy import DeviceProxy, register_device_proxy

from .async_client import AsyncWI5000GrpcClient
from .sync_client import WI5000GrpcClient
from .server import wi5000_grpc_server

_DEVICE_NAME = "WI5000Ctrl"
_ALIASES = ["wi5000"]

register_device_proxy(
    _DEVICE_NAME,
    async_client_cls=AsyncWI5000GrpcClient,
    sync_client_cls=WI5000GrpcClient,
    default_async_mode=False,
    aliases=_ALIASES,
)

__all__ = [
    "DeviceProxy",
    "WI5000GrpcClient",
    "AsyncWI5000GrpcClient",
    "wi5000_grpc_server",
]
