## 8. Security Considerations

### 8.1 Authentication Architecture

The vphone-mcp system uses a two-layer authentication model with clear boundaries:

#### 8.1.1 Layer 1: MCP Authentication (Out of Scope)

**Scope**: AI Client → MCP Server

| Aspect | Description |
|--------|-------------|
| **Handler** | FastMCP framework |
| **Documentation** | Not covered in this TDD |
| **Responsibility** | FastMCP handles AI client authentication |

**Note**: MCP layer authentication is managed entirely by FastMCP and is outside the scope of this document. Refer to FastMCP documentation for MCP client authentication details.

#### 8.1.2 Layer 2: Bridge Authentication (In Scope)

**Scope**: MCP Server → vphoned (via vphone-cli Bridge)

| Aspect | Description |
|--------|-------------|
| **Handler** | vphone-mcp bridge client |
| **Mechanism** | UDS connection authenticated via `auth` field in `hello` handshake |
| **Documentation** | Fully specified in this TDD |

**CRITICAL**: This document only describes Layer 2 (Bridge) authentication. Layer 1 (MCP) authentication is handled by FastMCP and is not described here.

#### 8.1.3 Bridge Authentication Details

**Token Configuration**:

| Parameter | Environment Variable | Description |
|-----------|---------------------|-------------|
| API Token | `VPHONE_API_TOKEN` | Required. Secret token for authentication |
| Session Timeout | `VPHONE_SESSION_TIMEOUT` | Default: 3600 seconds (1 hour) |

**Authentication Flow (UDS)**:

```mermaid
sequenceDiagram
    participant Client as MCP Server
    participant Bridge as vphone-cli Bridge
    participant Guest as vphoned
    
    Client->>Bridge: Connect to UDS
    Bridge-->>Client: Connection accepted
    Client->>Bridge: hello request with auth field
    Bridge->>Bridge: Validate token
    alt Token Invalid
        Bridge-->>Client: AUTHENTICATION_FAILED error
        Bridge->>Bridge: Close connection
    else Token Valid
        Bridge->>Guest: Forward hello (vsock)
        Guest-->>Bridge: hello response (caps)
        Bridge->>Bridge: Store authenticated session
        Bridge-->>Client: hello response with capabilities
        Note over Client,Bridge: Session authenticated for connection duration
    end
```

**Hello Request with Authentication**:

```json
{
  "v": 1,
  "t": "hello",
  "auth": "Bearer <token>"
}
```

**Authentication Failure Response**:

```json
{
  "v": 1,
  "t": "err",
  "code": "AUTHENTICATION_FAILED",
  "msg": "Invalid or missing authentication token"
}
```

**UDS Authentication Rules**:

| Rule | Description |
|------|-------------|
| Required | `auth` field is required in `hello` request |
| Format | Must be `Bearer <token>` format |
| One-time | Authentication only during handshake |
| Session-bound | Session remains authenticated for connection duration |
| **No per-request** | **No authentication required for subsequent requests** |

**Implementation Notes**:

- Server validates token against `VPHONE_API_TOKEN` environment variable
- Invalid tokens result in immediate connection closure
- Session is authenticated for the lifetime of the connection
- **No re-authentication required for subsequent requests**

#### 8.1.2 Rate Limiting

**CRITICAL**: Rate limiting is enforced at the **MCP layer** (FastMCP server), NOT at the bridge protocol layer.

| Layer | Rate Limiting | Notes |
|-------|---------------|-------|
| **MCP Server** | Yes | FastMCP enforces rate limits per client |
| **Bridge Protocol** | No | No HTTP-style headers or rate limit logic |

Rate limits prevent abuse and resource exhaustion. Limits are enforced per operation type.

| Operation Category | Rate Limit | Window | Operations |
|-------------------|------------|--------|------------|
| HID | 100 requests | 1 minute | `hid_press`, `hid_down`, `hid_up` |
| File | 20 requests | 1 minute | `file_list`, `file_get`, `file_put`, `file_put_confirm`, `file_upload_confirm`, `file_delete_confirm`, `file_rename_confirm`, `file_mkdir` |
| Location | 30 requests | 1 minute | `set_location`, `stop_location` |
| IPA | 2 requests | 1 hour | `ipa_install_preview`, `ipa_install_confirm` |

**Rate Limit Response**:

Rate limit errors use the standard `err` message with `RATE_LIMITED` code:

```json
{
  "v": 1,
  "t": "err",
  "id": "<request_id>",
  "code": "RATE_LIMITED",
  "msg": "Rate limit exceeded for file operations",
  "details": {
    "limit": 20,
    "window_seconds": 60,
    "retry_after": 45
  }
}
```

**Implementation Notes**:

- Rate limits tracked per-client (identified by API token hash)
- Sliding window algorithm for accurate rate limiting
- NO HTTP-style rate limit headers in bridge protocol (that is MCP layer concern)

#### 8.1.3 Destructive Operation Security

Destructive operations use a **two-layer security model**:

| Layer | Mechanism | Status | Description |
|-------|-----------|--------|-------------|
| **Primary** | Preview Tokens | Required | All destructive ops require preview + token |
| **Secondary** | Operation Signing | Optional | Additional HMAC verification for high-security |

**Preview Tokens (PRIMARY)**:

All destructive operations require a two-step process:

1. **Preview Step**: Returns `preview_token` bound to specific operation
2. **Confirm Step**: Requires valid `preview_token` to execute

| Operation | Preview Message | Confirm Message | Notes |
|-----------|-----------------|-----------------|-------|
| Delete | `file_delete_preview` | `file_delete_confirm` | Always requires two-step |
| Rename | `file_rename_preview` | `file_rename_confirm` | Always requires two-step |
| Upload (overwrite) | `file_put_preview` | `file_put_confirm` | Only when `overwrite=True` |
| IPA Install | `ipa_install_preview` | `ipa_install_confirm` | Always requires two-step |

**Upload Operations**:

| Operation | Flow | Notes |
|-----------|------|-------|
| `file_upload` | Single-step | No overwrite - creates new file only |
| `file_put` (overwrite=False) | Single-step | Creates new file, fails if exists |
| `file_put` (overwrite=True) | Two-step | Requires `file_put_preview` + `file_put_confirm` |

**Token Security**:
- Preview token is single-use
- Token expires after 5 minutes
- Token is bound to specific path/operation
- Token invalidated after use or expiration

**Operation Signing (OPTIONAL)**:

For high-security deployments, operation signing provides an additional verification layer.

**When Enabled**:
- Sign the `preview_token`, NOT the full operation
- Signature format: `HMAC-SHA256(token, preview_token)`
- Include signature in confirm message

**Example with Signing**:

```python
import hmac
import hashlib

def sign_preview_token(preview_token: str, api_token: str) -> str:
    """Sign a preview token for additional verification."""
    return hmac.new(
        api_token.encode(),
        preview_token.encode(),
        hashlib.sha256
    ).hexdigest()

# In confirm request
{
  "v": 1,
  "t": "file_delete_confirm",
  "id": "1a",
  "path": "/data/old.txt",
  "preview_token": "tok_abc123",
  "signature": sign_preview_token("tok_abc123", api_token)
}
```

**Default Configuration**:
- Preview tokens: **ALWAYS required** for destructive operations
- Operation signing: **OPTIONAL** (disabled by default)

#### 8.1.4 Validation Order (CRITICAL)

**Security Requirement**: Validation MUST occur in the following order to prevent unauthorized state probing:

```
Signature Validation → Idempotency Check → Execution
```

**Rationale**: If idempotency check occurs before signature validation, an attacker could probe system state by:
1. Sending requests with invalid signatures
2. Observing idempotency cache hit/miss responses
3. Inferring whether operations have been executed

**Implementation**:
- Signature validation MUST complete before any idempotency cache lookup
- This applies to all operations that support idempotency keys
- See TDD-5 Section 5.5.4 for detailed validation flow

### 8.2 Socket Security

- Unix domain socket uses filesystem permissions (0600)
- Socket directory (`~/.vphone/`) created with 0700 permissions
- No network exposure (UDS is local-only)

#### 8.2.1 Unix Socket Peer Credentials (Optional)

Unix Domain Sockets support peer credential checking via `SO_PEERCRED` (Linux) or `LOCAL_PEERCRED` (macOS).

**Status**: Optional defense-in-depth mechanism

| Aspect | Description |
|--------|-------------|
| **Primary Auth** | Bearer token in `hello` handshake |
| **Peer Creds** | Optional additional verification |
| **Purpose** | Defense-in-depth, not primary authentication |

**Implementation Notes**:

- Peer credential check can verify the connecting process UID/GID
- Provides additional assurance that connection is from expected source
- NOT a replacement for bearer token authentication
- May be useful in restricted deployment environments

**Example (Linux)**:

```python
import socket

def get_peer_credentials(sock: socket.socket) -> tuple[int, int, int]:
    """Get UID, GID, PID of connecting process (Linux only)."""
    # SO_PEERCRED = 17 on Linux
    creds = sock.getsockopt(socket.SOL_SOCKET, 17, 12)
    pid, uid, gid = struct.unpack('3i', creds)
    return uid, gid, pid
```

### 8.3 Input Validation

- All inputs validated via Pydantic models
- Path traversal prevention for file operations
- Numeric range validation for coordinates

### 8.4 Sensitive Data

- No credentials stored in configuration
- File contents handled in-memory only during transfer
- Logging excludes sensitive payload data

### 8.5 File System Security (CRITICAL)

**Context**: vphoned runs with **root privileges** inside the iOS VM. File operations could destroy the system if not properly restricted.

#### 8.5.1 Path Restrictions

**Allowed Base Paths** (whitelist):

| Path Pattern | Description |
|--------------|-------------|
| `/var/mobile/Documents` | User documents directory |
| `/var/mobile/Media/DCIM` | Camera photos/videos |
| `/var/mobile/Media/Pictures` | Saved images |
| `/var/tmp` | Temporary files |

**CRITICAL**: `/var/mobile/Library` has been **removed** from the whitelist as it contains keychains and sensitive application data.

**Blocked Paths** (blacklist):

| Path | Reason |
|------|--------|
| `/` | Root filesystem |
| `/System` | iOS system files |
| `/private` | Private system data |
| `/etc` | System configuration |
| `/var/db` | System databases |
| `/var/Keychains` | Security keychains |
| `/var/mobile/Library` | Contains keychains and sensitive data |
| `/var/containers/Bundle` | Application bundles |
| `/usr` | System binaries |
| `/bin`, `/sbin` | System executables |
| `/dev` | Device files |

#### 8.5.2 Path Validation Order (CRITICAL)

Path validation MUST occur in the following order to prevent bypass attacks:

```mermaid
flowchart TD
    A[Input Path] --> B[1. Normalize and Canonicalize]
    B --> C[2. Resolve Symlinks - Guest Side]
    C --> D[3. Check Path Traversal]
    D --> E[4. Check Whitelist - Exact Match]
    E --> F[5. Check Blacklist]
    F --> G{All Checks Pass?}
    G -->|Yes| H[Allow Operation]
    G -->|No| I[Reject with Error]
```

#### 8.5.2.1 Path Canonicalization Rules

All paths MUST be canonicalized before validation:

| Rule | Description | Example |
|------|-------------|---------|
| **Absolute Only** | Reject relative paths | `../file.txt` → REJECT |
| **Strip Trailing Separators** | Remove trailing `/` | `/path/to/dir/` → `/path/to/dir` |
| **Unicode NFC Normalization** | Normalize to NFC form | `café` → `café` (NFC) |
| **Reject `..` Components** | No parent directory traversal | `/var/mobile/../file` → REJECT |

#### 8.5.2.2 Path Normalization Algorithm

**CRITICAL**: The following algorithm MUST be applied in exact order for security:

```
ALGORITHM: Path Normalization

INPUT: path (string), follow_symlinks (boolean, default false)

1. REJECT if path is relative (does not start with /)
   → Return error: PATH_MUST_BE_ABSOLUTE

2. CONVERT to Unicode NFC normalized form
   → path = unicodedata.normalize('NFC', path)

3. REMOVE trailing slashes
   → path = path.rstrip('/')

4. REJECT if contains '..' component
   → Return error: PATH_TRAVERSAL_DETECTED

5. IF follow_symlinks = true:
      resolved = resolve_symlink_on_guest_side(path)
      IF resolved is outside allowed paths:
         → Return error: SYMLINK_FORBIDDEN
      path = resolved

6. FOR each component in path:
      IF component matches whitelist entry (exact match):
         → Continue to step 7
      IF component matches blacklist entry (exact match):
         → Return error: FORBIDDEN_PATH

7. RETURN normalized_path
```

**Security Properties**:

| Step | Security Property | Attack Prevented |
|------|-------------------|------------------|
| 1 | Absolute path required | Relative path traversal |
| 2 | Unicode normalization | Homograph attacks |
| 3 | Trailing slash removal | Directory bypass |
| 4 | No `..` components | Path traversal |
| 5 | Symlink resolution | Symlink escape attacks |
| 6 | Whitelist/blacklist check | Unauthorized access |

**Canonicalization Algorithm**:

```python
def canonicalize_path(path: str) -> str:
    """
    Canonicalize a path for security validation.
    
    Raises ValueError if path is invalid.
    """
    import unicodedata
    
    # 1. Must be absolute
    if not path.startswith("/"):
        raise ValueError("Path must be absolute")
    
    # 2. Unicode NFC normalization
    canonical = unicodedata.normalize("NFC", path)
    
    # 3. Strip trailing separators
    canonical = canonical.rstrip("/")
    
    # 4. Reject .. components (path traversal)
    if "/.." in canonical or canonical.startswith(".."):
        raise ValueError("Path traversal detected")
    
    # 5. Reject . components (redundant)
    while "/./" in canonical:
        canonical = canonical.replace("/./", "/")
    
    return canonical
```

**Validation Steps**:

1. **Normalize Path**: Remove redundant separators, resolve `.` segments
2. **Canonicalize Path**: Resolve to absolute canonical form
3. **Resolve Symlinks**: MUST occur on guest side (vphoned) where the filesystem exists
4. **Check Path Traversal**: Detect `..` sequences that escape allowed directories
5. **Check Whitelist**: Verify resolved path is exactly under an allowed base path (exact component match)
6. **Check Blacklist**: Verify resolved path is not in blocked areas

**CRITICAL: Exact Path Component Matching**:

Path whitelist checking MUST use exact path component matching, NOT prefix matching. This prevents bypass attacks like `/var/mobile/Documents2` matching `/var/mobile/Documents`.

**Incorrect (Prefix Matching)**:
```python
# WRONG: "/var/mobile/Documents2" would match
target_path.startswith("/var/mobile/Documents")
```

**Correct (Exact Component Matching)**:
```python
# RIGHT: "/var/mobile/Documents2" does NOT match
# Path must be exactly the whitelist entry OR start with entry + "/"
target_path == allowed or target_path.startswith(allowed + "/")
```

**Implementation**:

```python
class PathValidator:
    """Validates file paths for security with correct order."""
    
    BLOCKED_PATHS = {
        "/", "/System", "/private", "/etc", "/var/db",
        "/var/Keychains", "/var/mobile/Library", "/usr", "/bin", "/sbin", "/dev"
    }
    
    ALLOWED_BASE_PATHS = {
        "/var/mobile/Documents",
        "/var/mobile/Media/DCIM",
        "/var/mobile/Media/Pictures",
        "/var/tmp"
    }
    
    @staticmethod
    def canonicalize_path(path: str) -> str:
        """
        Canonicalize a path for security validation.
        
        Steps:
        1. Reject relative paths (must be absolute)
        2. Strip trailing separators
        3. Apply Unicode NFC normalization
        4. Reject paths with .. components
        """
        import unicodedata
        
        # Must be absolute
        if not path.startswith("/"):
            raise ValueError("Path must be absolute")
        
        # Unicode NFC normalization
        canonical = unicodedata.normalize("NFC", path)
        
        # Strip trailing separators
        canonical = canonical.rstrip("/")
        
        # Reject .. components (path traversal)
        if "/.." in canonical or canonical.startswith(".."):
            raise ValueError("Path traversal detected")
        
        return canonical
    
    @staticmethod
    def is_under_allowed_path(target_path: str, allowed_path: str) -> bool:
        """
        Check if target_path is exactly under allowed_path.
        
        Uses exact component matching to prevent bypass attacks.
        """
        return target_path == allowed_path or target_path.startswith(allowed_path + "/")
    
    @staticmethod
    def validate_path(path: str, resolved_path: str | None = None) -> tuple[bool, str]:
        """
        Validate a path for file operations.
        
        Args:
            path: Original input path
            resolved_path: Symlink-resolved path from guest side
        
        Returns:
            tuple of (is_valid, error_message)
        """
        try:
            # Step 1: Canonicalize path
            canonical = PathValidator.canonicalize_path(path)
        except ValueError as e:
            return (False, "PATH_TRAVERSAL_DETECTED")
        
        # Step 2: Use resolved path if provided (from guest)
        # Symlink resolution MUST happen on guest side
        target_path = resolved_path if resolved_path else canonical
        
        # Step 3: Check for path traversal in resolved path
        if ".." in target_path:
            return (False, "PATH_TRAVERSAL_DETECTED")
        
        # Step 4: Check whitelist with EXACT component matching
        is_allowed = any(
            PathValidator.is_under_allowed_path(target_path, allowed)
            for allowed in PathValidator.ALLOWED_BASE_PATHS
        )
        if not is_allowed:
            return (False, "FORBIDDEN_PATH")
        
        # Step 5: Check blacklist with exact component matching
        for blocked in PathValidator.BLOCKED_PATHS:
            if PathValidator.is_under_allowed_path(target_path, blocked):
                return (False, "FORBIDDEN_PATH")
        
        return (True, "")
```

#### 8.5.3 Symlink Handling

**CRITICAL**: Symlink resolution MUST occur on the guest side (vphoned) because:
- Host cannot resolve symlinks in the guest filesystem
- Symlinks can point outside allowed directories
- Symlinks can chain through multiple hops

**Protocol Support**:

```python
class FileGetInput(BaseModel):
    """Input for downloading a file."""
    path: str = Field(description="Absolute path to file")
    include_content: bool = Field(default=False)
    encoding: FileEncoding = Field(default=FileEncoding.METADATA_ONLY)
    max_size_mb: float = Field(default=3.0)  # Changed from 10.0
    follow_symlinks: bool = Field(default=False, description="Resolve symlinks on guest side")
```

**Behavior**:

| `follow_symlinks` | Behavior |
|-------------------|----------|
| `False` (default) | Return error if path is a symlink |
| `True` | vphoned resolves symlink, validates target, returns target content |

**Error Response for Symlink**:

```json
{
  "error": "SYMLINK_DETECTED",
  "code": "SYMLINK_DETECTED",
  "message": "Path is a symlink. Set follow_symlinks=true to resolve.",
  "details": {
    "path": "/var/mobile/Documents/link",
    "symlink_target": "/var/Keychains"  // Only shown if blocked
  }
}
```

#### 8.5.4 Two-Step Deletion (CRITICAL)

To prevent accidental data loss, file deletion requires a two-step process.

**Step 1: Preview Deletion**:

```python
# vphone_file_delete_preview - Preview what would be deleted
class FileDeletePreviewInput(BaseModel):
    """Input for previewing a deletion operation."""
    path: str = Field(description="Absolute path to delete")

class FileDeletePreviewOutput(BaseModel):
    """Output from deletion preview."""
    path: str
    would_delete: list[str]  # All files/dirs that would be deleted
    total_size: int  # Total bytes that would be freed
    preview_token: str  # Token required for actual deletion
    token_expires: float  # Unix timestamp when token expires (5 minutes)
```

**Step 2: Execute Deletion**:

```python
class FileDeleteInput(BaseModel):
    """Input for deleting a file or directory."""
    path: str = Field(description="Absolute path to delete")
    preview_token: str = Field(description="Token from preview step")
    dry_run: bool = Field(default=True, description="Preview without deleting - default is TRUE")
```

**Flow**:

```mermaid
sequenceDiagram
    participant Agent as AI Agent
    participant MCP as MCP Server
    participant Guest as vphoned
    
    Agent->>MCP: vphone_file_delete_preview path=/data
    MCP->>Guest: file_delete_preview
    Guest-->>MCP: would_delete, preview_token
    MCP-->>Agent: Preview with token
    
    Note over Agent: Review what would be deleted
    
    Agent->>MCP: vphone_file_delete path=/data, preview_token=xyz
    MCP->>MCP: Validate token not expired
    MCP->>Guest: file_delete with signature
    Guest-->>MCP: Success
    MCP-->>Agent: Deleted
```

**Token Security**:

- Preview token is single-use
- Token expires after 5 minutes
- Token is bound to specific path
- Token invalidated after use or expiration

#### 8.5.5 Destructive Operation Defaults

**CRITICAL**: All destructive operations MUST use two-step preview/confirm flow.

| Operation | Flow | Requires Preview Token | Notes |
|-----------|------|------------------------|-------|
| `file_delete` | Two-step | Yes | `file_delete_preview` → `file_delete_confirm` |
| `file_rename` | Two-step | Yes | `file_rename_preview` → `file_rename_confirm` |
| `file_put` (overwrite=True) | Two-step | Yes | `file_put_preview` → `file_put_confirm` |
| `file_put` (overwrite=False) | Single-step | No | Creates new file only, fails if exists |
| `file_upload` | Two-step | Yes | `file_upload_preview` → `file_upload_confirm` |
| `ipa_install` | Two-step | Yes | `ipa_install_preview` → `ipa_install_confirm` |

**Note**: `file_put` without overwrite does NOT require two-step flow as it only creates new files and fails if the file already exists.

**Updated Models**:

```python
class FileDeleteInput(BaseModel):
    """Input for deleting a file or directory."""
    path: str = Field(description="Absolute path to delete")
    preview_token: str = Field(description="Token from vphone_file_delete_preview")
    confirm: bool = Field(default=True, description="Explicit confirmation required")

class FileRenameInput(BaseModel):
    """Input for renaming/moving a file or directory."""
    from_path: str = Field(description="Source absolute path")
    to_path: str = Field(description="Destination absolute path")
    preview_token: str = Field(description="Token from vphone_file_rename_preview")
    confirm: bool = Field(default=True, description="Explicit confirmation required")

class FilePutInput(BaseModel):
    """Input for uploading a file without overwrite."""
    path: str = Field(description="Destination absolute path")
    content_base64: str = Field(description="File content encoded as base64")
    permissions: str = Field(default="644", description="Unix permissions")

class FilePutConfirmInput(BaseModel):
    """Input for uploading a file with overwrite."""
    path: str = Field(description="Destination absolute path")
    content_base64: str = Field(description="File content encoded as base64")
    permissions: str = Field(default="644", description="Unix permissions")
    preview_token: str = Field(description="Token from vphone_file_put_preview")
    confirm: bool = Field(default=True, description="Explicit confirmation required")

class IPAInstallConfirmInput(BaseModel):
    """Input for executing IPA installation."""
    ipa_path: str = Field(description="Remote path to IPA file on guest")
    preview_token: str = Field(description="Token from vphone_ipa_install_preview")
    registration: IPARegistration = Field(default=IPARegistration.USER)
    confirm: bool = Field(default=True, description="Explicit confirmation required")
```

#### 8.5.6 Symlink Resolution Protocol

**Guest-Side Resolution**:

The vphoned daemon performs symlink resolution and returns the resolved path for validation.

**Protocol Extension**:

```json
// Request with follow_symlinks
{
  "v": 1,
  "t": "file_get",
  "id": "2b",
  "path": "/var/mobile/Documents/link",
  "follow_symlinks": true
}

// Response with resolved path
{
  "v": 1,
  "t": "file_data",
  "id": "2b",
  "size": 1024,
  "resolved_path": "/var/mobile/Documents/actual_file.txt"
}
```

**Error if Symlink Points to Restricted Area**:

```json
{
  "v": 1,
  "t": "err",
  "id": "2b",
  "code": "SYMLINK_FORBIDDEN",
  "msg": "Symlink target is in restricted area",
  "details": {
    "original_path": "/var/mobile/Documents/link",
    "resolved_path": "/var/Keychains/keychain.db"
  }
}
```

### 8.6 Token Usage Optimization

#### 8.6.1 File Size Limits

**Problem**: iPhone screenshots and media files can be multiple MB, consuming excessive tokens when returned as base64.

**Solution**: Implement size limits and metadata-only responses.

**CRITICAL**: Default `max_file_size_mb` is now **3 MB** (under 4 MB protocol limit).

| Parameter | Default | Configurable | Description |
|-----------|---------|--------------|-------------|
| `max_file_size_mb` | 3 MB | Yes | Maximum file size for content return (under 4 MB protocol limit) |
| `max_screenshot_size_mb` | 5 MB | Yes | Maximum screenshot size |
| `truncate_large_files` | True | Yes | Truncate or reject large files |

**Behavior for Large Files**:

```json
// Response for file exceeding limit
{
  "metadata": {
    "name": "screenshot.png",
    "path": "/var/mobile/Documents/screenshot.png",
    "size": 15728640,
    "is_dir": false,
    "mtime": 1709834567.89,
    "mime_type": "image/png",
    "truncated": true,
    "recovery_path": "/tmp/vphone_recovery/screenshot_abc123.png"
  },
  "content": null,
  "size_warning": "File exceeds 3 MB limit. Use out-of-band retrieval or increase max_size_mb.",
  "recovery_path": "/tmp/vphone_recovery/screenshot_abc123.png"
}
```

#### 8.6.2 Binary Encoding Fallback

When content is too large for inline return, the system provides a fallback mechanism.

**Fallback Behavior**:

1. If file size > `max_file_size_mb`, save to temp file
2. Return `recovery_path` in response
3. Temp files cleaned up after 1 hour

**Recovery Path Format**:

| Component | Description |
|-----------|-------------|
| Base directory | `/tmp/vphone_recovery/` |
| Filename | `<original_name>_<request_id>.<ext>` |
| TTL | 1 hour |

**Example**:

```json
{
  "metadata": {
    "name": "large_file.db",
    "size": 52428800,
    "truncated": true
  },
  "content": null,
  "size_warning": "File exceeds 3 MB limit. Saved to recovery path.",
  "recovery_path": "/tmp/vphone_recovery/large_file_1a2b3c.db"
}
```

#### 8.6.3 Binary File Handling

**Detection**: Files are detected as binary by:
1. MIME type detection (images, videos, databases)
2. Null byte presence in first 512 bytes
3. File extension heuristics

**Encoding Options**:

| Encoding | Use Case | Token Impact |
|----------|----------|--------------|
| `metadata_only` | Default for all files | Minimal (just metadata) |
| `base64` | Small binary files (< 1 MB) | ~33% size increase |
| `hex` | Debugging, small files | 100% size increase |

#### 8.6.4 Screenshot-Specific Tool

**Rationale**: Screenshots are common operations that should not consume excessive tokens.

```python
# vphone_screenshot_metadata - Returns only metadata, no image data
class ScreenshotMetadataInput(BaseModel):
    path: str = Field(description="Path to screenshot file")

class ScreenshotMetadata(BaseModel):
    path: str
    width: int      # e.g., 1170 for iPhone 12
    height: int     # e.g., 2532 for iPhone 12
    format: str     # PNG, JPEG, HEIC
    size_bytes: int
    mtime: float
```

This allows AI agents to:
1. List screenshots in a directory
2. Get dimensions and format without image data
3. Decide whether to download full content based on size

---

## 9. Audit & Observability

### 9.1 Structured Logging

All operations are logged in structured JSON format for analysis and debugging.

#### 9.1.1 Log Format

```json
{
  "timestamp": "2026-03-07T18:00:00.000Z",
  "level": "INFO",
  "operation": "file_get",
  "path": "/var/mobile/Documents/file.txt",
  "user": "token_hash_abc123",
  "result": "success",
  "duration_ms": 45,
  "request_id": "1a2b3c",
  "client_ip": "127.0.0.1"
}
```

#### 9.1.2 Log Fields

| Field | Type | Description |
|-------|------|-------------|
| `timestamp` | ISO 8601 | UTC timestamp |
| `level` | string | Log level: DEBUG, INFO, WARN, ERROR |
| `operation` | string | Operation type (e.g., `file_get`, `hid_press`) |
| `path` | string | File path (for file operations) |
| `user` | string | Hashed API token for identification |
| `result` | string | `success`, `failure`, `blocked` |
| `duration_ms` | integer | Operation duration in milliseconds |
| `request_id` | string | Unique request identifier |
| `client_ip` | string | Client IP address |
| `error_code` | string | Error code if failed |
| `error_message` | string | Error message if failed |

### 9.2 Log Retention

| Parameter | Value | Description |
|-----------|-------|-------------|
| `log_retention_days` | 7 | Days to retain logs |
| `log_rotation` | daily | Rotation frequency |
| `log_max_size_mb` | 100 | Maximum log file size |
| `log_compression` | gzip | Compress rotated logs |

**Rotation Policy**:

- Logs rotated daily at midnight UTC
- Compressed logs retained for 7 days
- Automatic cleanup of expired logs

### 9.3 Performance Metrics

#### 9.3.1 Latency Histogram

Track operation latency distribution.

| Metric | Description |
|--------|-------------|
| `operation_latency_bucket` | Histogram of operation latencies |
| `operation_latency_sum` | Total latency across all operations |
| `operation_latency_count` | Count of operations |

**Buckets** (milliseconds): 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000

#### 9.3.2 Throughput Counter

Track operations per second.

| Metric | Description |
|--------|-------------|
| `operations_total` | Total operations by type |
| `operations_per_second` | Current operations per second |
| `bytes_transferred` | Total bytes transferred |

#### 9.3.3 Error Rate

Track error rates by type.

| Metric | Description |
|--------|-------------|
| `errors_total` | Total errors by error code |
| `error_rate` | Error rate percentage |

### 9.4 Security Event Logging

All security-relevant events are logged with additional context.

#### 9.4.1 Security Event Types

| Event Type | Description | Log Level |
|------------|-------------|-----------|
| `AUTH_FAILURE` | Failed authentication attempt | WARN |
| `SESSION_EXPIRED` | Session expired during request | INFO |
| `RATE_LIMIT_EXCEEDED` | Rate limit violation | WARN |
| `PATH_BLOCKED` | Access to blocked path attempted | WARN |
| `PATH_TRAVERSAL` | Path traversal attempt detected | ERROR |
| `SYMLINK_BLOCKED` | Symlink to restricted area blocked | WARN |
| `SIGNATURE_INVALID` | Invalid operation signature | ERROR |
| `SIGNATURE_EXPIRED` | Expired operation signature | WARN |

#### 9.4.2 Security Log Format

```json
{
  "timestamp": "2026-03-07T18:00:00.000Z",
  "level": "WARN",
  "event_type": "PATH_BLOCKED",
  "operation": "file_get",
  "path": "/var/Keychains/keychain.db",
  "user": "token_hash_abc123",
  "client_ip": "127.0.0.1",
  "reason": "blacklist",
  "details": {
    "blocked_path": "/var/Keychains",
    "allowed_paths": ["/var/mobile/Documents", "/var/mobile/Media/DCIM"]
  }
}
```

#### 9.4.3 Security Alert Thresholds

| Event Type | Threshold | Window | Action |
|------------|-----------|--------|--------|
| `AUTH_FAILURE` | 5 | 1 minute | Log alert, optional block |
| `RATE_LIMIT_EXCEEDED` | 10 | 1 minute | Log alert |
| `PATH_TRAVERSAL` | 3 | 1 minute | Log alert, potential block |
| `SIGNATURE_INVALID` | 3 | 1 minute | Log alert, potential block |

### 9.5 Observability Integration

#### 9.5.1 Metrics Export

Metrics are exported in Prometheus format at `/metrics` endpoint.

**Security Requirements**:

| Requirement | Description |
|-------------|-------------|
| **Authentication** | Metrics endpoint requires API token authentication |
| **Access Control** | Only accessible by authenticated admin users |
| **Rate Limited** | Metrics endpoint has separate rate limit (10 req/min) |

**Example Metrics**:

```
# HELP vphone_operations_total Total operations by type
# TYPE vphone_operations_total counter
vphone_operations_total{operation="file_get",result="success"} 1234

# HELP vphone_operation_latency_seconds Operation latency histogram
# TYPE vphone_operation_latency_seconds histogram
vphone_operation_latency_seconds_bucket{operation="file_get",le="0.01"} 100
vphone_operation_latency_seconds_bucket{operation="file_get",le="0.025"} 250

# HELP vphone_errors_total Total errors by code
# TYPE vphone_errors_total counter
vphone_errors_total{code="RATE_LIMIT_EXCEEDED"} 5
```

#### 9.5.2 Health Check Endpoint

Health check available at `/health`:

**Security Requirements**:

| Requirement | Description |
|-------------|-------------|
| **Separate Socket** | Health endpoint on separate Unix socket (`~/.vphone/health.sock`) |
| **No Auth Required** | Health check does not require authentication (for monitoring) |
| **Limited Info** | Only returns connection status, no sensitive data |

```json
{
  "status": "healthy",
  "version": "1.3.0",
  "uptime_seconds": 86400,
  "connection_status": "connected",
  "last_successful_operation": "2026-03-07T17:59:00.000Z"
}
```

#### 9.5.3 Security Event Log Access

Security event logs contain sensitive information and require restricted access:

| Requirement | Description |
|-------------|-------------|
| **File Permissions** | Log files have 0600 permissions |
| **Directory Permissions** | Log directory has 0700 permissions |
| **Access Auditing** | All log access is logged |
| **Log Rotation** | Automatic rotation with compression |
| **Retention** | 7 days default, configurable |
