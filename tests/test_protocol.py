"""
Tests for protocol message models.
"""

import pytest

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
    decode_response,
    encode_hello,
    encode_request,
    is_hello_message,
    validate_request_id,
)
from vphone_mcp.models.enums import Feature, MessageType, ResponseType


class TestBridgeRequest:
    """Tests for BridgeRequest model."""

    def test_create_request(self) -> None:
        """Test creating a basic request."""
        request = BridgeRequest(type=MessageType.PING, id="test123")

        assert request.type == MessageType.PING
        assert request.id == "test123"
        assert request.payload == {}

    def test_request_with_payload(self) -> None:
        """Test creating a request with payload."""
        request = BridgeRequest(
            type=MessageType.LOCATION,
            id="loc123",
            payload={"latitude": 45.0, "longitude": -75.0},
        )

        assert request.type == MessageType.LOCATION
        assert request.payload["latitude"] == 45.0

    def test_request_optional_id(self) -> None:
        """Test that ID is optional."""
        request = BridgeRequest(type=MessageType.PING)

        assert request.id is None

    def test_request_id_pattern_validation(self) -> None:
        """Test request ID pattern validation."""
        BridgeRequest(type=MessageType.PING, id="abc123")
        BridgeRequest(type=MessageType.PING, id="test_id-123")

        with pytest.raises(Exception):
            BridgeRequest(type=MessageType.PING, id="invalid!")

    def test_request_frozen(self) -> None:
        """Test that request is immutable."""
        request = BridgeRequest(type=MessageType.PING, id="test")

        with pytest.raises(Exception):
            request.id = "changed"


class TestBridgeResponse:
    """Tests for BridgeResponse model."""

    def test_success_response(self) -> None:
        """Test creating a success response."""
        response = BridgeResponse(
            type=ResponseType.OK,
            id="test123",
            payload={"status": "ok"},
        )

        assert response.type == ResponseType.OK
        assert response.id == "test123"
        assert response.code is None

    def test_error_response(self) -> None:
        """Test creating an error response."""
        response = BridgeResponse(
            type=ResponseType.ERR,
            id="test123",
            code="PROTOCOL_ERROR",
            message="Connection failed",
        )

        assert response.type == ResponseType.ERR
        assert response.code == "PROTOCOL_ERROR"
        assert response.message == "Connection failed"

    def test_response_frozen(self) -> None:
        """Test that response is immutable."""
        response = BridgeResponse(type=ResponseType.OK, id="test")

        with pytest.raises(Exception):
            response.id = "changed"


class TestHelloRequest:
    """Tests for HelloRequest model."""

    def test_create_hello(self) -> None:
        """Test creating a hello request."""
        request = HelloRequest()

        assert request.type == MessageType.HELLO
        assert request.version == 1

    def test_hello_with_auth(self) -> None:
        """Test creating a hello request with auth."""
        request = HelloRequest(auth="test-token")

        assert request.auth == "test-token"

    def test_hello_custom_version(self) -> None:
        """Test creating a hello request with custom version."""
        request = HelloRequest(version=2)

        assert request.version == 2


class TestHelloResponse:
    """Tests for HelloResponse model."""

    def test_create_hello_response(self) -> None:
        """Test creating a hello response."""
        response = HelloResponse(
            version=1,
            features=[Feature.HID, Feature.LOCATION, Feature.FILE],
        )

        assert response.version == 1
        assert len(response.features) == 3

    def test_hello_response_defaults(self) -> None:
        """Test hello response default values."""
        response = HelloResponse(version=1)

        assert response.name == "vphoned"
        assert response.features == []
        assert response.min_version == 1
        assert response.max_version == 1


class TestPingRequest:
    """Tests for PingRequest model."""

    def test_create_ping(self) -> None:
        """Test creating a ping request."""
        request = PingRequest(id="ping123")

        assert request.type == MessageType.PING
        assert request.id == "ping123"


class TestPingResponse:
    """Tests for PingResponse model."""

    def test_create_pong(self) -> None:
        """Test creating a pong response."""
        response = PingResponse(id="ping123", timestamp=12345.67)

        assert response.type == ResponseType.OK
        assert response.id == "ping123"
        assert response.timestamp == 12345.67


class TestVersionRequest:
    """Tests for VersionRequest model."""

    def test_create_version(self) -> None:
        """Test creating a version request."""
        request = VersionRequest(id="ver123")

        assert request.type == MessageType.VERSION
        assert request.id == "ver123"


class TestVersionResponse:
    """Tests for VersionResponse model."""

    def test_create_version_response(self) -> None:
        """Test creating a version response."""
        response = VersionResponse(
            id="ver123",
            version="1.0.0",
            protocol_version=1,
            features=[Feature.HID],
        )

        assert response.type == ResponseType.OK
        assert response.version == "1.0.0"
        assert response.protocol_version == 1


class TestErrorResponse:
    """Tests for ErrorResponse model."""

    def test_create_error(self) -> None:
        """Test creating an error response."""
        response = ErrorResponse(
            code="PROTOCOL_ERROR",
            message="Invalid message format",
        )

        assert response.type == ResponseType.ERR
        assert response.code == "PROTOCOL_ERROR"
        assert response.message == "Invalid message format"

    def test_error_with_details(self) -> None:
        """Test creating an error response with details."""
        response = ErrorResponse(
            id="test123",
            code="FILE_NOT_FOUND",
            message="File not found",
            details={"path": "/test/file"},
        )

        assert response.details == {"path": "/test/file"}


class TestBinaryHeader:
    """Tests for BinaryHeader model."""

    def test_create_binary_header(self) -> None:
        """Test creating a binary header."""
        header = BinaryHeader(
            type=MessageType.FILE_DATA,
            id="file123",
            size=1024,
        )

        assert header.type == MessageType.FILE_DATA
        assert header.size == 1024

    def test_binary_header_with_path(self) -> None:
        """Test creating a binary header with path."""
        header = BinaryHeader(
            type=MessageType.FILE_DATA,
            id="file123",
            size=1024,
            path="/test/file",
        )

        assert header.path == "/test/file"


class TestIsHelloMessage:
    """Tests for is_hello_message function."""

    def test_is_hello_with_type_field(self) -> None:
        """Test detecting hello message with type field."""
        assert is_hello_message({"type": "hello"})
        assert not is_hello_message({"type": "ping"})

    def test_is_hello_with_t_field(self) -> None:
        """Test detecting hello message with t field."""
        assert is_hello_message({"t": "hello"})
        assert not is_hello_message({"t": "ping"})

    def test_is_hello_missing_type(self) -> None:
        """Test detecting hello message with missing type."""
        assert not is_hello_message({})


class TestValidateRequestId:
    """Tests for validate_request_id function."""

    def test_valid_id(self) -> None:
        """Test validation passes for valid IDs."""
        assert validate_request_id({"id": "abc123"}) is None
        assert validate_request_id({"id": "test_id-123"}) is None

    def test_hello_exempt(self) -> None:
        """Test that hello message is exempt from ID requirement."""
        assert validate_request_id({"type": "hello"}) is None

    def test_missing_id(self) -> None:
        """Test validation fails for missing ID."""
        result = validate_request_id({"type": "ping"})
        assert result is not None
        assert "ID" in result

    def test_invalid_pattern(self) -> None:
        """Test validation fails for invalid ID pattern."""
        result = validate_request_id({"id": "invalid!"})
        assert result is not None

    def test_empty_id(self) -> None:
        """Test validation fails for empty ID."""
        result = validate_request_id({"id": ""})
        assert result is not None


class TestEncodeRequest:
    """Tests for encode_request function."""

    def test_encode_basic_request(self) -> None:
        """Test encoding a basic request."""
        request = BridgeRequest(type=MessageType.PING, id="test123")
        encoded = encode_request(request)

        assert encoded["t"] == "ping"
        assert encoded["id"] == "test123"
        assert encoded["v"] == 1

    def test_encode_request_with_payload(self) -> None:
        """Test encoding a request with payload."""
        request = BridgeRequest(
            type=MessageType.LOCATION,
            id="loc123",
            payload={"latitude": 45.0, "longitude": -75.0},
        )
        encoded = encode_request(request)

        assert encoded["latitude"] == 45.0
        assert encoded["longitude"] == -75.0

    def test_encode_request_no_id(self) -> None:
        """Test encoding a request without ID."""
        request = BridgeRequest(type=MessageType.PING)
        encoded = encode_request(request)

        assert "id" not in encoded


class TestEncodeHello:
    """Tests for encode_hello function."""

    def test_encode_hello_basic(self) -> None:
        """Test encoding a basic hello request."""
        request = HelloRequest()
        encoded = encode_hello(request)

        assert encoded["t"] == "hello"
        assert encoded["v"] == 1

    def test_encode_hello_with_auth(self) -> None:
        """Test encoding a hello request with auth."""
        request = HelloRequest(auth="test-token")
        encoded = encode_hello(request)

        assert encoded["auth"] == "test-token"


class TestDecodeResponse:
    """Tests for decode_response function."""

    def test_decode_ok_response(self) -> None:
        """Test decoding an OK response."""
        data = {"t": "ok", "id": "test123", "status": "ready"}
        response = decode_response(data)

        assert isinstance(response, BridgeResponse)
        assert response.type == ResponseType.OK
        assert response.id == "test123"
        assert response.payload == {"status": "ready"}

    def test_decode_error_response(self) -> None:
        """Test decoding an error response."""
        data = {
            "t": "err",
            "id": "test123",
            "code": "PROTOCOL_ERROR",
            "msg": "Invalid format",
        }
        response = decode_response(data)

        assert isinstance(response, ErrorResponse)
        assert response.type == ResponseType.ERR
        assert response.code == "PROTOCOL_ERROR"
        assert response.message == "Invalid format"

    def test_decode_response_with_type_field(self) -> None:
        """Test decoding response with type field instead of t."""
        data = {"type": "ok", "id": "test123"}
        response = decode_response(data)

        assert response.type == ResponseType.OK

    def test_decode_response_with_message_field(self) -> None:
        """Test decoding response with message field instead of msg."""
        data = {
            "t": "err",
            "code": "ERROR",
            "message": "Error message",
        }
        response = decode_response(data)

        assert response.message == "Error message"
