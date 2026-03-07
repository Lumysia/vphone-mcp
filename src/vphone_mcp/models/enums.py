"""
VPhone MCP Protocol Enums and Constants.

This module defines all protocol constants, error codes, type enumerations,
and security constants for the vphone-mcp bridge communication layer.
"""

from enum import Enum, IntEnum


class MessageType(str, Enum):
    """Protocol message types for bridge communication."""

    HELLO = "hello"
    PING = "ping"
    PONG = "pong"
    VERSION = "version"
    HID = "hid"
    LOCATION = "location"
    LOCATION_STOP = "location_stop"
    FILE_LIST = "file_list"
    FILE_GET = "file_get"
    FILE_PUT = "file_put"
    FILE_PUT_PREVIEW = "file_put_preview"
    FILE_PUT_CONFIRM = "file_put_confirm"
    FILE_MKDIR = "file_mkdir"
    FILE_DELETE_PREVIEW = "file_delete_preview"
    FILE_DELETE_CONFIRM = "file_delete_confirm"
    FILE_RENAME_PREVIEW = "file_rename_preview"
    FILE_RENAME_CONFIRM = "file_rename_confirm"
    FILE_UPLOAD_PREVIEW = "file_upload_preview"
    FILE_UPLOAD_CONFIRM = "file_upload_confirm"
    FILE_DATA = "file_data"
    FILE_RESULT = "file_result"
    FILE_LIST_RESULT = "file_list_result"
    SCREENSHOT_METADATA = "screenshot_metadata"
    DEVMODE = "devmode"
    IPA_INSTALL_PREVIEW = "ipa_install_preview"
    IPA_INSTALL_CONFIRM = "ipa_install_confirm"


class ResponseType(str, Enum):
    """Response message types."""

    OK = "ok"
    ERR = "err"


class ErrorCode(str, Enum):
    """Protocol error codes for bridge communication."""

    NOT_CONNECTED = "NOT_CONNECTED"
    CONNECTION_TIMEOUT = "CONNECTION_TIMEOUT"
    CONNECTION_LOST = "CONNECTION_LOST"
    CONNECTION_UNAVAILABLE = "CONNECTION_UNAVAILABLE"
    HANDSHAKE_FAILED = "HANDSHAKE_FAILED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    UNAUTHORIZED = "UNAUTHORIZED"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    CONCURRENCY_LIMIT_EXCEEDED = "CONCURRENCY_LIMIT_EXCEEDED"
    SIGNATURE_INVALID = "SIGNATURE_INVALID"
    SIGNATURE_EXPIRED = "SIGNATURE_EXPIRED"
    FORBIDDEN_PATH = "FORBIDDEN_PATH"
    PATH_TRAVERSAL_DETECTED = "PATH_TRAVERSAL_DETECTED"
    SYMLINK_DETECTED = "SYMLINK_DETECTED"
    SYMLINK_FORBIDDEN = "SYMLINK_FORBIDDEN"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    FILE_EXISTS = "FILE_EXISTS"
    PREVIEW_REQUIRED = "PREVIEW_REQUIRED"
    PREVIEW_TOKEN_INVALID = "PREVIEW_TOKEN_INVALID"
    CONFIRMATION_REQUIRED = "CONFIRMATION_REQUIRED"
    REQUEST_TIMEOUT = "REQUEST_TIMEOUT"
    REQUEST_CANCELLED = "REQUEST_CANCELLED"
    PROTOCOL_ERROR = "PROTOCOL_ERROR"
    VERSION_MISMATCH = "VERSION_MISMATCH"
    XPC_NOT_AVAILABLE = "XPC_NOT_AVAILABLE"
    DEVMODE_ARM_FAILED = "DEVMODE_ARM_FAILED"
    IPA_INSTALL_FAILED = "IPA_INSTALL_FAILED"


class ConnectionState(str, Enum):
    """Connection state machine states."""

    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"


class HIDPage(IntEnum):
    """HID usage page identifiers for agent-friendly usage."""

    CONSUMER = 0x0C
    KEYBOARD = 0x07


class HIDUsagePage(IntEnum):
    """HID usage page identifiers (alias for HIDPage)."""

    CONSUMER = 0x0C
    KEYBOARD = 0x07


class HIDUsage(IntEnum):
    """HID usage codes for Consumer Page (0x0C)."""

    POWER = 0x30
    HOME = 0x40
    VOLUME_UP = 0xE9
    VOLUME_DOWN = 0xEA


class FileType(str, Enum):
    """File system entry types."""

    FILE = "file"
    DIRECTORY = "directory"
    SYMLINK = "symlink"
    UNKNOWN = "unknown"


class FileEncoding(str, Enum):
    """File content encoding options for transfer."""

    BASE64 = "base64"
    HEX = "hex"
    METADATA_ONLY = "metadata_only"


class DeveloperModeAction(str, Enum):
    """Developer mode action types."""

    STATUS = "status"
    ENABLE = "enable"


class IPARegistration(str, Enum):
    """IPA installation registration types."""

    USER = "User"
    SYSTEM = "System"


class Feature(str, Enum):
    """Bridge capability feature identifiers."""

    HID = "hid"
    LOCATION = "location"
    FILE = "file"
    DEVMODE = "devmode"
    IPA_INSTALL = "ipa_install"


class Priority(IntEnum):
    """Operation priority levels for scheduling."""

    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3


PROTOCOL_VERSION: int = 1
HEADER_SIZE: int = 4
MAX_PAYLOAD_SIZE: int = 4 * 1024 * 1024
MAX_MESSAGE_SIZE: int = 16 * 1024 * 1024

LENGTH_PREFIX_BYTES: int = 4

BRIDGE_SOCKET_PATH: str = "~/.vphone/bridge.sock"
BRIDGE_SOCKET_PERMISSIONS: int = 0o600

DEFAULT_TIMEOUT_SECONDS: float = 30.0
CONNECT_TIMEOUT_SECONDS: float = 10.0
SHUTDOWN_TIMEOUT_SECONDS: float = 10.0

REQUEST_ID_MAX_LENGTH: int = 16

ALLOWED_PATHS: frozenset[str] = frozenset(
    {
        "/var/mobile",
        "/private/var/mobile",
    }
)

PREVIEW_TOKEN_EXPIRY_SECONDS: int = 300

DEFAULT_RATE_LIMIT_PER_SECOND: int = 10

HMAC_ALGORITHM: str = "sha256"

RECONNECT_INITIAL_DELAY_SECONDS: float = 1.0
RECONNECT_MAX_DELAY_SECONDS: float = 30.0
RECONNECT_MULTIPLIER: float = 2.0
RECONNECT_MAX_RETRIES: int = 5
RECONNECT_JITTER_PERCENT: float = 0.1

RATE_LIMIT_HID_REQUESTS: int = 100
RATE_LIMIT_HID_WINDOW_SECONDS: int = 60
RATE_LIMIT_FILE_REQUESTS: int = 20
RATE_LIMIT_FILE_WINDOW_SECONDS: int = 60
RATE_LIMIT_LOCATION_REQUESTS: int = 30
RATE_LIMIT_LOCATION_WINDOW_SECONDS: int = 60
RATE_LIMIT_IPA_REQUESTS: int = 2
RATE_LIMIT_IPA_WINDOW_SECONDS: int = 3600

SESSION_TIMEOUT_DEFAULT_SECONDS: int = 3600

MAX_CONCURRENT_OPERATIONS: int = 10
