from typing import Any, Literal, Optional, overload

from .async_client import AsyncWI5000GrpcClient as AsyncWI5000GrpcClient
from .sync_client import WI5000GrpcClient as WI5000GrpcClient
from .server import wi5000_grpc_server as wi5000_grpc_server

@overload
def DeviceProxy(
    device_class: Literal["WI5000Ctrl"],
    *args: Any,
    async_mode: Literal[False] = False,
    forward_logs: bool = True,
    **kwargs: Any,
) -> WI5000GrpcClient: ...

@overload
def DeviceProxy(
    device_class: Literal["WI5000Ctrl"],
    *args: Any,
    async_mode: Literal[True],
    forward_logs: bool = True,
    **kwargs: Any,
) -> AsyncWI5000GrpcClient: ...

@overload
def DeviceProxy(
    device_class: Literal["wi5000"],
    *args: Any,
    async_mode: Literal[False] = False,
    forward_logs: bool = True,
    **kwargs: Any,
) -> WI5000GrpcClient: ...

@overload
def DeviceProxy(
    device_class: Literal["wi5000"],
    *args: Any,
    async_mode: Literal[True],
    forward_logs: bool = True,
    **kwargs: Any,
) -> AsyncWI5000GrpcClient: ...

@overload
def DeviceProxy(
    device_class: str,
    *args: Any,
    async_mode: Optional[bool] = None,
    forward_logs: bool = True,
    **kwargs: Any,
) -> Any: ...

__all__ = [
    "DeviceProxy",
    "WI5000GrpcClient",
    "AsyncWI5000GrpcClient",
    "wi5000_grpc_server",
]
