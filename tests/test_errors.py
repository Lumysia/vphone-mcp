"""
Tests for error hierarchy and mapping.
"""

import pytest

from vphone_mcp.errors.exceptions import (
    AuthenticationError,
    ConcurrencyLimitError,
    ConfigurationError,
    ConnectionLostError,
    ConnectionTimeoutError,
    ConnectionUnavailableError,
    FileNotFoundError,
    FileTooLargeError,
    GuestCommandError,
    HandshakeError,
    NotConnectedError,
    PathSecurityError,
    PreviewRequiredError,
    ProtocolError,
    RateLimitError,
    RequestCancelledError,
    RequestTimeoutError,
    SecurityError,
    SignatureError,
    SymlinkError,
    VPhoneError,
    create_error_response,
    error_from_code,
)
from vphone_mcp.models.enums import ErrorCode


class TestExceptionHierarchy:
    """Tests for exception hierarchy."""

    def test_base_exception(self) -> None:
        """Test base VPhoneError."""
        error = VPhoneError("Test error", ErrorCode.PROTOCOL_ERROR)

        assert error.message == "Test error"
        assert error.code == ErrorCode.PROTOCOL_ERROR
        assert error.details is None

    def test_exception_with_details(self) -> None:
        """Test exception with details."""
        error = VPhoneError(
            "Test error",
            ErrorCode.PROTOCOL_ERROR,
            details={"field": "type"},
        )

        assert error.details == {"field": "type"}

    def test_to_dict(self) -> None:
        """Test serialization to dict."""
        error = VPhoneError(
            "Test error",
            ErrorCode.PROTOCOL_ERROR,
            details={"field": "type"},
        )

        result = error.to_dict()

        assert result["code"] == ErrorCode.PROTOCOL_ERROR.value
        assert result["message"] == "Test error"
        assert result["details"] == {"field": "type"}

    def test_to_dict_none_details(self) -> None:
        """Test serialization with None details."""
        error = VPhoneError("Test error", ErrorCode.PROTOCOL_ERROR)

        result = error.to_dict()

        assert result["details"] is None

    def test_inheritance(self) -> None:
        """Test exception inheritance."""
        assert issubclass(NotConnectedError, VPhoneError)
        assert issubclass(ConnectionTimeoutError, VPhoneError)
        assert issubclass(SecurityError, VPhoneError)
        assert issubclass(AuthenticationError, SecurityError)
        assert issubclass(AuthenticationError, VPhoneError)


class TestConnectionErrors:
    """Tests for connection-related exceptions."""

    def test_not_connected(self) -> None:
        """Test NotConnectedError."""
        error = NotConnectedError("Not connected to bridge")

        assert error.code == ErrorCode.NOT_CONNECTED
        assert "Not connected" in error.message

    def test_connection_timeout(self) -> None:
        """Test ConnectionTimeoutError."""
        error = ConnectionTimeoutError("Connection timed out")

        assert error.code == ErrorCode.CONNECTION_TIMEOUT
        assert "timed out" in error.message

    def test_connection_lost(self) -> None:
        """Test ConnectionLostError."""
        error = ConnectionLostError("Connection lost during request")

        assert error.code == ErrorCode.CONNECTION_LOST

    def test_connection_unavailable(self) -> None:
        """Test ConnectionUnavailableError."""
        error = ConnectionUnavailableError("Bridge reconnecting")

        assert error.code == ErrorCode.CONNECTION_UNAVAILABLE

    def test_handshake_error(self) -> None:
        """Test HandshakeError."""
        error = HandshakeError("Handshake failed")

        assert error.code == ErrorCode.HANDSHAKE_FAILED


class TestRequestErrors:
    """Tests for request-related exceptions."""

    def test_request_timeout(self) -> None:
        """Test RequestTimeoutError."""
        error = RequestTimeoutError("Request timed out")

        assert error.code == ErrorCode.REQUEST_TIMEOUT

    def test_request_cancelled(self) -> None:
        """Test RequestCancelledError."""
        error = RequestCancelledError("Request was cancelled")

        assert error.code == ErrorCode.REQUEST_CANCELLED

    def test_protocol_error(self) -> None:
        """Test ProtocolError."""
        error = ProtocolError("Invalid message format")

        assert error.code == ErrorCode.PROTOCOL_ERROR


class TestSecurityErrors:
    """Tests for security-related exceptions."""

    def test_authentication_error(self) -> None:
        """Test AuthenticationError."""
        error = AuthenticationError("Authentication failed")

        assert error.code == ErrorCode.AUTHENTICATION_FAILED

    def test_path_security_error(self) -> None:
        """Test PathSecurityError."""
        error = PathSecurityError("Path access denied")

        assert error.code == ErrorCode.FORBIDDEN_PATH

    def test_rate_limit_error(self) -> None:
        """Test RateLimitError."""
        error = RateLimitError("Rate limit exceeded")

        assert error.code == ErrorCode.RATE_LIMIT_EXCEEDED

    def test_signature_error(self) -> None:
        """Test SignatureError."""
        error = SignatureError("Invalid signature")

        assert error.code == ErrorCode.SIGNATURE_INVALID


class TestFileSystemErrors:
    """Tests for file system exceptions."""

    def test_file_not_found(self) -> None:
        """Test FileNotFoundError."""
        error = FileNotFoundError("File not found")

        assert error.code == ErrorCode.FILE_NOT_FOUND

    def test_file_too_large(self) -> None:
        """Test FileTooLargeError."""
        error = FileTooLargeError("File exceeds limit")

        assert error.code == ErrorCode.FILE_TOO_LARGE

    def test_symlink_error(self) -> None:
        """Test SymlinkError."""
        error = SymlinkError("Symlink detected")

        assert error.code == ErrorCode.SYMLINK_DETECTED

    def test_preview_required(self) -> None:
        """Test PreviewRequiredError for destructive operations."""
        error = PreviewRequiredError("Preview required for delete")

        assert error.code == ErrorCode.PREVIEW_REQUIRED


class TestGuestErrors:
    """Tests for guest-side exceptions."""

    def test_guest_command_error(self) -> None:
        """Test GuestCommandError."""
        error = GuestCommandError("XPC command failed")

        assert error.code == ErrorCode.XPC_NOT_AVAILABLE


class TestOtherErrors:
    """Tests for other exceptions."""

    def test_configuration_error(self) -> None:
        """Test ConfigurationError."""
        error = ConfigurationError("Invalid configuration")

        assert error.code == ErrorCode.PROTOCOL_ERROR

    def test_concurrency_limit_error(self) -> None:
        """Test ConcurrencyLimitError."""
        error = ConcurrencyLimitError("Too many concurrent operations")

        assert error.code == ErrorCode.CONCURRENCY_LIMIT_EXCEEDED


class TestErrorFromCode:
    """Tests for error_from_code function."""

    def test_error_from_code_not_connected(self) -> None:
        """Test creating NotConnectedError from code."""
        error = error_from_code(
            ErrorCode.NOT_CONNECTED.value,
            "Not connected to bridge",
        )

        assert isinstance(error, NotConnectedError)
        assert error.message == "Not connected to bridge"

    def test_error_from_code_connection_timeout(self) -> None:
        """Test creating ConnectionTimeoutError from code."""
        error = error_from_code(
            ErrorCode.CONNECTION_TIMEOUT.value,
            "Connection timed out",
        )

        assert isinstance(error, ConnectionTimeoutError)

    def test_error_from_code_file_not_found(self) -> None:
        """Test creating FileNotFoundError from code."""
        error = error_from_code(
            ErrorCode.FILE_NOT_FOUND.value,
            "File not found",
        )

        assert isinstance(error, FileNotFoundError)

    def test_error_from_code_with_details(self) -> None:
        """Test creating exception from code with details."""
        error = error_from_code(
            ErrorCode.FILE_NOT_FOUND.value,
            "File not found",
            details={"path": "/test/file"},
        )

        assert error.details == {"path": "/test/file"}

    def test_error_from_code_authentication(self) -> None:
        """Test creating AuthenticationError from code."""
        error = error_from_code(
            ErrorCode.AUTHENTICATION_FAILED.value,
            "Auth failed",
        )

        assert isinstance(error, AuthenticationError)

    def test_error_from_code_unauthorized(self) -> None:
        """Test that UNAUTHORIZED maps to AuthenticationError."""
        error = error_from_code(
            ErrorCode.UNAUTHORIZED.value,
            "Unauthorized",
        )

        assert isinstance(error, AuthenticationError)

    def test_error_from_code_session_expired(self) -> None:
        """Test that SESSION_EXPIRED maps to AuthenticationError."""
        error = error_from_code(
            ErrorCode.SESSION_EXPIRED.value,
            "Session expired",
        )

        assert isinstance(error, AuthenticationError)

    def test_error_from_code_rate_limit(self) -> None:
        """Test creating RateLimitError from code."""
        error = error_from_code(
            ErrorCode.RATE_LIMIT_EXCEEDED.value,
            "Rate limit exceeded",
        )

        assert isinstance(error, RateLimitError)

    def test_error_from_code_signature_invalid(self) -> None:
        """Test creating SignatureError from code."""
        error = error_from_code(
            ErrorCode.SIGNATURE_INVALID.value,
            "Invalid signature",
        )

        assert isinstance(error, SignatureError)

    def test_error_from_code_signature_expired(self) -> None:
        """Test that SIGNATURE_EXPIRED maps to SignatureError."""
        error = error_from_code(
            ErrorCode.SIGNATURE_EXPIRED.value,
            "Signature expired",
        )

        assert isinstance(error, SignatureError)

    def test_error_from_code_preview_required(self) -> None:
        """Test creating PreviewRequiredError from code."""
        error = error_from_code(
            ErrorCode.PREVIEW_REQUIRED.value,
            "Preview required",
        )

        assert isinstance(error, PreviewRequiredError)

    def test_error_from_code_preview_token_invalid(self) -> None:
        """Test that PREVIEW_TOKEN_INVALID maps to PreviewRequiredError."""
        error = error_from_code(
            ErrorCode.PREVIEW_TOKEN_INVALID.value,
            "Invalid preview token",
        )

        assert isinstance(error, PreviewRequiredError)

    def test_error_from_code_confirmation_required(self) -> None:
        """Test that CONFIRMATION_REQUIRED maps to PreviewRequiredError."""
        error = error_from_code(
            ErrorCode.CONFIRMATION_REQUIRED.value,
            "Confirmation required",
        )

        assert isinstance(error, PreviewRequiredError)

    def test_unknown_error_code(self) -> None:
        """Test unknown error code returns base exception."""
        error = error_from_code("UNKNOWN_CODE", "Unknown error")

        assert isinstance(error, VPhoneError)
        assert error.message == "Unknown error"


class TestCreateErrorResponse:
    """Tests for create_error_response function."""

    def test_create_error_response(self) -> None:
        """Test creating JSON error response."""
        error = NotConnectedError("Not connected")
        response = create_error_response(error)

        assert response["type"] == "err"
        assert response["code"] == ErrorCode.NOT_CONNECTED.value
        assert response["message"] == "Not connected"

    def test_create_error_response_with_details(self) -> None:
        """Test creating error response with details."""
        error = VPhoneError(
            "Invalid field",
            ErrorCode.PROTOCOL_ERROR,
            details={"field": "path"},
        )
        response = create_error_response(error)

        assert response["details"] == {"field": "path"}

    def test_create_error_response_none_details(self) -> None:
        """Test creating error response with None details."""
        error = NotConnectedError("Not connected")
        response = create_error_response(error)

        assert response["details"] is None


class TestExceptionRaising:
    """Tests that exceptions can be raised and caught properly."""

    def test_raise_and_catch_base(self) -> None:
        """Test raising and catching base exception."""
        with pytest.raises(VPhoneError) as exc_info:
            raise VPhoneError("Test error", ErrorCode.PROTOCOL_ERROR)

        assert exc_info.value.message == "Test error"

    def test_raise_and_catch_specific(self) -> None:
        """Test raising specific exception and catching as base."""
        with pytest.raises(VPhoneError) as exc_info:
            raise NotConnectedError("Not connected")

        assert isinstance(exc_info.value, NotConnectedError)

    def test_catch_by_specific_type(self) -> None:
        """Test catching by specific exception type."""
        with pytest.raises(NotConnectedError) as exc_info:
            raise NotConnectedError("Not connected")

        assert exc_info.value.code == ErrorCode.NOT_CONNECTED

    def test_exception_message_in_str(self) -> None:
        """Test that exception message appears in string representation."""
        error = NotConnectedError("Not connected to bridge")

        assert "Not connected to bridge" in str(error)


class TestErrorCodeValues:
    """Tests for error code enum values."""

    def test_error_code_values(self) -> None:
        """Test that error codes have expected string values."""
        assert ErrorCode.NOT_CONNECTED.value == "NOT_CONNECTED"
        assert ErrorCode.CONNECTION_TIMEOUT.value == "CONNECTION_TIMEOUT"
        assert ErrorCode.AUTHENTICATION_FAILED.value == "AUTHENTICATION_FAILED"
        assert ErrorCode.FILE_NOT_FOUND.value == "FILE_NOT_FOUND"
        assert ErrorCode.PREVIEW_REQUIRED.value == "PREVIEW_REQUIRED"

    def test_all_error_codes_are_strings(self) -> None:
        """Test that all error codes are string values."""
        for code in ErrorCode:
            assert isinstance(code.value, str)
