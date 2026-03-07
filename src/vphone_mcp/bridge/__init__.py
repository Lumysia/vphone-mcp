"""
Bridge communication layer for vPhone MCP.

Implements the TCP/IP protocol for communicating with vphone-cli daemon,
including message framing, handshake, and request/response handling.
"""

from vphone_mcp.bridge.client import BridgeClient
from vphone_mcp.bridge.framing import (
    FrameDecoder,
    FrameEncoder,
    MessageTooLargeError,
    decode_frame,
    encode_frame,
)
from vphone_mcp.bridge.protocol import (
    BinaryHeader,
    BridgeRequest,
    BridgeResponse,
    ErrorResponse,
    HelloRequest,
    HelloResponse,
    PingRequest,
    PingResponse,
    VersionRequest,
    VersionResponse,
    decode_hello_response,
    decode_response,
    encode_hello,
    encode_request,
    is_hello_message,
    validate_request_id,
)

__all__ = [
    "BridgeClient",
    "FrameDecoder",
    "FrameEncoder",
    "MessageTooLargeError",
    "decode_frame",
    "encode_frame",
    "BridgeRequest",
    "BridgeResponse",
    "BinaryHeader",
    "HelloRequest",
    "HelloResponse",
    "PingRequest",
    "PingResponse",
    "VersionRequest",
    "VersionResponse",
    "ErrorResponse",
    "encode_request",
    "encode_hello",
    "decode_response",
    "decode_hello_response",
    "is_hello_message",
    "validate_request_id",
]
