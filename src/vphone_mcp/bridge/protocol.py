"""
Protocol message models for vphone bridge communication.
Defines the structure of all request and response messages.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from vphone_mcp.models.enums import (
    PROTOCOL_VERSION,
    Feature,
    MessageType,
    ResponseType,
)


class BridgeRequest(BaseModel):
    """A request message sent to the bridge."""

    model_config = ConfigDict(frozen=True)

    type: MessageType
    id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    payload: dict[str, Any] = Field(default_factory=dict)


class BridgeResponse(BaseModel):
    """A response message received from the bridge."""

    model_config = ConfigDict(frozen=True)

    type: ResponseType
    id: str | None = None
    code: str | None = None
    message: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class HelloRequest(BaseModel):
    """Hello handshake request - exempt from ID requirement."""

    model_config = ConfigDict(frozen=True)

    type: Literal[MessageType.HELLO] = MessageType.HELLO
    version: int = PROTOCOL_VERSION
    auth: str | None = None


class HelloResponse(BaseModel):
    """Hello handshake response."""

    model_config = ConfigDict(frozen=True)

    type: Literal[ResponseType.OK] = ResponseType.OK
    version: int
    name: str = "vphoned"
    features: list[Feature] = Field(default_factory=list)
    min_version: int = PROTOCOL_VERSION
    max_version: int = PROTOCOL_VERSION


class PingRequest(BaseModel):
    """Ping health check request."""

    model_config = ConfigDict(frozen=True)

    type: Literal[MessageType.PING] = MessageType.PING
    id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{1,64}$")


class PingResponse(BaseModel):
    """Pong health check response."""

    model_config = ConfigDict(frozen=True)

    type: Literal[ResponseType.OK] = ResponseType.OK
    id: str
    timestamp: float


class VersionRequest(BaseModel):
    """Version query request."""

    model_config = ConfigDict(frozen=True)

    type: Literal[MessageType.VERSION] = MessageType.VERSION
    id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{1,64}$")


class VersionResponse(BaseModel):
    """Version query response."""

    model_config = ConfigDict(frozen=True)

    type: Literal[ResponseType.OK] = ResponseType.OK
    id: str
    version: str
    protocol_version: int
    features: list[Feature] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Error response from the bridge."""

    model_config = ConfigDict(frozen=True)

    type: Literal[ResponseType.ERR] = ResponseType.ERR
    id: str | None = None
    code: str
    message: str
    details: dict[str, Any] | None = None


class BinaryHeader(BaseModel):
    """Header for binary file transfer messages."""

    model_config = ConfigDict(frozen=True)

    type: MessageType
    id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    size: int = Field(..., ge=0)
    encoding: str | None = None
    path: str | None = None


def is_hello_message(data: dict[str, Any]) -> bool:
    """Check if a message is a hello request (exempt from ID requirement)."""
    return data.get("type") == MessageType.HELLO.value or data.get("t") == "hello"


def validate_request_id(data: dict[str, Any]) -> str | None:
    """Validate request ID field, returning error message if invalid."""
    if is_hello_message(data):
        return None

    id_value = data.get("id") or data.get("id")
    if id_value is None:
        return "Request ID is required for non-hello messages"

    if not isinstance(id_value, str):
        return "Request ID must be a string"

    import re

    if not re.match(r"^[a-zA-Z0-9_-]{1,64}$", id_value):
        return f"Request ID '{id_value}' does not match required pattern"

    return None


def encode_request(request: BridgeRequest) -> dict[str, Any]:
    """Encode a request to wire format."""
    result: dict[str, Any] = {
        "v": PROTOCOL_VERSION,
        "t": request.type.value,
    }

    if request.id is not None:
        result["id"] = request.id

    if request.payload:
        result.update(request.payload)

    return result


def encode_hello(request: HelloRequest) -> dict[str, Any]:
    """Encode a hello request to wire format."""
    result: dict[str, Any] = {
        "v": request.version,
        "t": request.type.value,
    }

    if request.auth is not None:
        result["auth"] = request.auth

    return result


def decode_response(data: dict[str, Any]) -> BridgeResponse | ErrorResponse:
    """Decode a response from wire format."""
    type_value = data.get("t", data.get("type"))

    if type_value == ResponseType.ERR.value:
        return ErrorResponse(
            type=ResponseType.ERR,
            id=data.get("id"),
            code=data.get("code", "PROTOCOL_ERROR"),
            message=data.get("msg", data.get("message", "Unknown error")),
            details=data.get("details"),
        )

    return BridgeResponse(
        type=ResponseType.OK,
        id=data.get("id"),
        code=data.get("code"),
        message=data.get("msg", data.get("message")),
        payload={
            k: v
            for k, v in data.items()
            if k not in ("v", "t", "id", "code", "msg", "message", "details")
        },
    )


def decode_hello_response(data: dict[str, Any]) -> HelloResponse:
    """Decode a hello response from wire format."""
    features_raw = data.get("features", data.get("caps", []))
    features = []
    for f in features_raw:
        if isinstance(f, str):
            try:
                features.append(Feature(f))
            except ValueError:
                pass

    return HelloResponse(
        type=ResponseType.OK,
        version=data.get("v", data.get("version", PROTOCOL_VERSION)),
        name=data.get("name", "vphoned"),
        features=features,
        min_version=data.get("min_v", data.get("min_version", PROTOCOL_VERSION)),
        max_version=data.get("max_v", data.get("max_version", PROTOCOL_VERSION)),
    )
