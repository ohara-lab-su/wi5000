from typing import Any, Literal, Optional, overload

from grpc_frame.grpc_client import AsyncGrpcClient
from .client import WI5000GrpcClient as WI5000GrpcClient
from .server import wi5000_grpc_server as wi5000_grpc_server

@overload
def DeviceProxy(
    device_class: Literal["WI5000Ctrl"],
    *args: Any,
    async_mode: Literal[False] = False,
    **kwargs: Any,
) -> WI5000GrpcClient: ...

@overload
def DeviceProxy(
    device_class: Literal["WI5000Ctrl"],
    *args: Any,
    async_mode: Literal[True],
    **kwargs: Any,
) -> AsyncGrpcClient: ...

@overload
def DeviceProxy(
    device_class: Literal["wi5000"],
    *args: Any,
    async_mode: Literal[False] = False,
    **kwargs: Any,
) -> WI5000GrpcClient: ...

@overload
def DeviceProxy(
    device_class: Literal["wi5000"],
    *args: Any,
    async_mode: Literal[True],
    **kwargs: Any,
) -> AsyncGrpcClient: ...

@overload
def DeviceProxy(
    device_class: str,
    *args: Any,
    async_mode: Optional[bool] = None,
    **kwargs: Any,
) -> Any: ...

__all__ = [
    "DeviceProxy",
    "WI5000GrpcClient",
    "wi5000_grpc_server",
]
