"""
VPhone MCP Exception Hierarchy.

This module defines the authoritative exception hierarchy for vphone-mcp,
mapping all exceptions to protocol error codes for bridge communication.
"""

from typing import Any

from vphone_mcp.models.enums import ErrorCode


__all__ = [
    "VPhoneError",
    "ConnectionError",
    "NotConnectedError",
    "ConnectionTimeoutError",
    "ConnectionLostError",
    "ConnectionUnavailableError",
    "HandshakeError",
    "RequestError",
    "RequestTimeoutError",
    "RequestCancelledError",
    "ProtocolError",
    "SecurityError",
    "AuthenticationError",
    "PathSecurityError",
    "RateLimitError",
    "SignatureError",
    "FileSystemError",
    "FileNotFoundError",
    "FileExistsError",
    "FileTooLargeError",
    "SymlinkError",
    "PreviewRequiredError",
    "GuestError",
    "GuestCommandError",
    "ConfigurationError",
    "ConcurrencyLimitError",
    "create_error_response",
    "error_from_code",
    "ERROR_CODE_MAP",
]


class VPhoneError(Exception):
    """Base exception for all vphone-mcp errors."""

    code: ErrorCode = ErrorCode.PROTOCOL_ERROR
    message: str
    details: dict[str, Any] | None

    def __init__(
        self,
        message: str,
        code: ErrorCode | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        if code is not None:
            self.code = code
        self.details = details
        super().__init__(message)

    def to_dict(self) -> dict[str, Any]:
        """Serialize exception for JSON response."""
        return {
            "type": "err",
            "code": self.code.value,
            "message": self.message,
            "details": self.details,
        }


class ConnectionError(VPhoneError):
    """Base for connection-related errors."""


class NotConnectedError(ConnectionError):
    """Operation requires active connection."""

    code = ErrorCode.NOT_CONNECTED


class ConnectionTimeoutError(ConnectionError):
    """Connection attempt timed out."""

    code = ErrorCode.CONNECTION_TIMEOUT


class ConnectionLostError(ConnectionError):
    """Connection lost during request."""

    code = ErrorCode.CONNECTION_LOST


class ConnectionUnavailableError(ConnectionError):
    """Bridge is reconnecting, try again later."""

    code = ErrorCode.CONNECTION_UNAVAILABLE


class HandshakeError(ConnectionError):
    """Handshake with bridge failed."""

    code = ErrorCode.HANDSHAKE_FAILED


class RequestError(VPhoneError):
    """Base for request-related errors."""


class RequestTimeoutError(RequestError):
    """Request timed out."""

    code = ErrorCode.REQUEST_TIMEOUT


class RequestCancelledError(RequestError):
    """Request was cancelled."""

    code = ErrorCode.REQUEST_CANCELLED


class ProtocolError(RequestError):
    """Protocol-level error."""

    code = ErrorCode.PROTOCOL_ERROR


class SecurityError(VPhoneError):
    """Base for security-related errors."""


class AuthenticationError(SecurityError):
    """Authentication failed."""

    code = ErrorCode.AUTHENTICATION_FAILED


class PathSecurityError(SecurityError):
    """Path access denied by security policy."""

    code = ErrorCode.FORBIDDEN_PATH


class RateLimitError(SecurityError):
    """Rate limit exceeded."""

    code = ErrorCode.RATE_LIMIT_EXCEEDED


class SignatureError(SecurityError):
    """HMAC signature validation failed."""

    code = ErrorCode.SIGNATURE_INVALID


class FileSystemError(VPhoneError):
    """Base for file system errors."""


class FileNotFoundError(FileSystemError):
    """File or directory not found."""

    code = ErrorCode.FILE_NOT_FOUND


class FileExistsError(FileSystemError):
    """File already exists."""

    code = ErrorCode.FILE_EXISTS


class FileTooLargeError(FileSystemError):
    """File exceeds size limit."""

    code = ErrorCode.FILE_TOO_LARGE


class SymlinkError(FileSystemError):
    """Symlink detected and forbidden."""

    code = ErrorCode.SYMLINK_DETECTED


class PreviewRequiredError(FileSystemError):
    """Destructive operation requires preview first."""

    code = ErrorCode.PREVIEW_REQUIRED


class GuestError(VPhoneError):
    """Base for guest-side errors."""


class GuestCommandError(GuestError):
    """Guest command execution failed."""

    code = ErrorCode.XPC_NOT_AVAILABLE


class ConfigurationError(VPhoneError):
    """Configuration error."""

    code = ErrorCode.PROTOCOL_ERROR


class ConcurrencyLimitError(VPhoneError):
    """Too many concurrent operations."""

    code = ErrorCode.CONCURRENCY_LIMIT_EXCEEDED


def create_error_response(error: VPhoneError) -> dict[str, Any]:
    """Create a JSON-serializable error response."""
    return error.to_dict()


ERROR_CODE_MAP: dict[str, type[VPhoneError]] = {
    ErrorCode.NOT_CONNECTED.value: NotConnectedError,
    ErrorCode.CONNECTION_TIMEOUT.value: ConnectionTimeoutError,
    ErrorCode.CONNECTION_LOST.value: ConnectionLostError,
    ErrorCode.CONNECTION_UNAVAILABLE.value: ConnectionUnavailableError,
    ErrorCode.HANDSHAKE_FAILED.value: HandshakeError,
    ErrorCode.AUTHENTICATION_FAILED.value: AuthenticationError,
    ErrorCode.UNAUTHORIZED.value: AuthenticationError,
    ErrorCode.SESSION_EXPIRED.value: AuthenticationError,
    ErrorCode.RATE_LIMIT_EXCEEDED.value: RateLimitError,
    ErrorCode.CONCURRENCY_LIMIT_EXCEEDED.value: ConcurrencyLimitError,
    ErrorCode.SIGNATURE_INVALID.value: SignatureError,
    ErrorCode.SIGNATURE_EXPIRED.value: SignatureError,
    ErrorCode.FORBIDDEN_PATH.value: PathSecurityError,
    ErrorCode.PATH_TRAVERSAL_DETECTED.value: PathSecurityError,
    ErrorCode.SYMLINK_DETECTED.value: SymlinkError,
    ErrorCode.SYMLINK_FORBIDDEN.value: PathSecurityError,
    ErrorCode.FILE_TOO_LARGE.value: FileTooLargeError,
    ErrorCode.FILE_NOT_FOUND.value: FileNotFoundError,
    ErrorCode.FILE_EXISTS.value: FileExistsError,
    ErrorCode.PREVIEW_REQUIRED.value: PreviewRequiredError,
    ErrorCode.PREVIEW_TOKEN_INVALID.value: PreviewRequiredError,
    ErrorCode.CONFIRMATION_REQUIRED.value: PreviewRequiredError,
    ErrorCode.REQUEST_TIMEOUT.value: RequestTimeoutError,
    ErrorCode.REQUEST_CANCELLED.value: RequestCancelledError,
    ErrorCode.PROTOCOL_ERROR.value: ProtocolError,
    ErrorCode.VERSION_MISMATCH.value: HandshakeError,
    ErrorCode.XPC_NOT_AVAILABLE.value: GuestCommandError,
    ErrorCode.DEVMODE_ARM_FAILED.value: GuestCommandError,
    ErrorCode.IPA_INSTALL_FAILED.value: GuestCommandError,
}


def error_from_code(
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> VPhoneError:
    """Create appropriate exception from error code."""
    error_class = ERROR_CODE_MAP.get(code, VPhoneError)
    return error_class(message=message, details=details)
