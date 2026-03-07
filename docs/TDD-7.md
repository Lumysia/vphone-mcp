## 7. Error Handling Strategy

### 7.1 Exception Hierarchy

```
VPhoneError (base)
├── ConnectionError
│   ├── NotConnectedError
│   ├── ConnectionTimeoutError
│   ├── ConnectionLostError
│   ├── ConnectionUnavailableError
│   └── HandshakeError
├── RequestError
│   ├── RequestTimeoutError
│   ├── RequestCancelledError
│   └── ProtocolError
├── SecurityError
│   ├── AuthenticationError
│   ├── PathSecurityError
│   ├── RateLimitError
│   └── SignatureError
├── FileSystemError
│   ├── FileNotFoundError
│   ├── FileTooLargeError
│   ├── SymlinkError
│   └── PreviewRequiredError
├── GuestError
│   └── GuestCommandError
└── ConfigurationError
```

### 7.2 Protocol Error Code to Python Exception Mapping

**CRITICAL**: This table defines the authoritative mapping between protocol error codes and Python exceptions.

| Protocol Code | Python Exception | HTTP Equivalent |
|---------------|------------------|-----------------|
| `NOT_CONNECTED` | `NotConnectedError` | 503 |
| `CONNECTION_TIMEOUT` | `ConnectionTimeoutError` | 504 |
| `CONNECTION_LOST` | `ConnectionLostError` | 503 |
| `CONNECTION_UNAVAILABLE` | `ConnectionUnavailableError` | 503 |
| `HANDSHAKE_FAILED` | `HandshakeError` | 502 |
| `AUTHENTICATION_FAILED` | `AuthenticationError` | 401 |
| `UNAUTHORIZED` | `AuthenticationError` | 401 |
| `SESSION_EXPIRED` | `AuthenticationError` | 401 |
| `RATE_LIMIT_EXCEEDED` | `RateLimitError` | 429 |
| `CONCURRENCY_LIMIT_EXCEEDED` | `ConcurrencyLimitError` | 429 |
| `SIGNATURE_INVALID` | `SignatureError` | 403 |
| `SIGNATURE_EXPIRED` | `SignatureError` | 403 |
| `FORBIDDEN_PATH` | `PathSecurityError` | 403 |
| `PATH_TRAVERSAL_DETECTED` | `PathSecurityError` | 403 |
| `SYMLINK_DETECTED` | `SymlinkError` | 403 |
| `SYMLINK_FORBIDDEN` | `PathSecurityError` | 403 |
| `FILE_TOO_LARGE` | `FileTooLargeError` | 413 |
| `FILE_NOT_FOUND` | `FileNotFoundError` | 404 |
| `PREVIEW_REQUIRED` | `PreviewRequiredError` | 400 |
| `PREVIEW_TOKEN_INVALID` | `PreviewRequiredError` | 400 |
| `CONFIRMATION_REQUIRED` | `PreviewRequiredError` | 400 |
| `REQUEST_TIMEOUT` | `RequestTimeoutError` | 504 |
| `REQUEST_CANCELLED` | `RequestCancelledError` | 499 |
| `PROTOCOL_ERROR` | `ProtocolError` | 400 |
| `VERSION_MISMATCH` | `HandshakeError` | 400 |
| `XPC_NOT_AVAILABLE` | `GuestCommandError` | 503 |
| `DEVMODE_ARM_FAILED` | `GuestCommandError` | 500 |
| `IPA_INSTALL_FAILED` | `GuestCommandError` | 500 |

### 7.3 Exception Definitions

```python
class VPhoneError(Exception):
    """Base exception for all vphone-mcp errors."""
    def __init__(self, message: str, code: str | None = None, details: dict | None = None):
        self.message = message
        self.code = code or "UNKNOWN_ERROR"
        self.details = details or {}
        super().__init__(message)

class ConnectionLostError(VPhoneError):
    """Connection lost during request."""
    def __init__(self, message: str = "Connection lost during request", details: dict | None = None):
        super().__init__(message, "CONNECTION_LOST", details)

class ConnectionUnavailableError(VPhoneError):
    """Bridge is reconnecting, try again later."""
    def __init__(self, message: str = "Connection unavailable, currently reconnecting", details: dict | None = None):
        super().__init__(message, "CONNECTION_UNAVAILABLE", details)

class AuthenticationError(VPhoneError):
    """Authentication failed."""
    def __init__(self, message: str = "Authentication failed", details: dict | None = None):
        super().__init__(message, "AUTHENTICATION_FAILED", details)

class PathSecurityError(VPhoneError):
    """Path access denied by security policy."""
    def __init__(self, message: str = "Access to path is blocked", details: dict | None = None):
        super().__init__(message, "FORBIDDEN_PATH", details)

class PreviewRequiredError(VPhoneError):
    """Destructive operation requires preview first."""
    def __init__(self, message: str = "Preview required before operation", details: dict | None = None):
        super().__init__(message, "PREVIEW_REQUIRED", details)

class ConcurrencyLimitError(VPhoneError):
    """Too many concurrent operations."""
    def __init__(self, message: str = "Maximum concurrent operations reached", details: dict | None = None):
        super().__init__(message, "CONCURRENCY_LIMIT_EXCEEDED", details)
```

### 7.4 Error Response Format

All exceptions are converted to structured error responses:

```python
class ErrorResponse(BaseModel):
    """Standardized error response format."""
    success: bool = False
    error: ErrorInfo

class ErrorInfo(BaseModel):
    """Structured error information."""
    code: str           # Protocol error code
    message: str        # Human-readable message
    details: dict | None = None  # Additional context
```

### 7.5 Error Handling Best Practices

1. **Always use protocol codes**: Map all errors to protocol error codes
2. **Include details**: Provide actionable context in the `details` field
3. **Preserve original error**: Include original error message in details when wrapping
4. **Log security events**: Security errors should trigger security event logging
