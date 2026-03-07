## 3. Bridge Protocol Specification

### 3.1 Framing Format

All messages use length-prefixed JSON framing:

```
+----------------+------------------------+
| 4 bytes        | N bytes                |
| Big-endian     | UTF-8 JSON             |
| length         | payload                |
+----------------+------------------------+
```

**Constants**:
- `HEADER_SIZE = 4`
- `MAX_PAYLOAD_SIZE = 4 * 1024 * 1024` (4 MB)
- `PROTOCOL_VERSION = 1`

### 3.2 Binary Framing for File Transfers

For operations involving binary data (file uploads/downloads), the protocol uses hybrid framing:

**Binary Message Format**:

```
+----------------+------------------------+------------------+
| 4 bytes        | N bytes                | M bytes          |
| Big-endian     | UTF-8 JSON header      | Raw binary data  |
| length         | (ends with })          |                  |
+----------------+------------------------+------------------+
```

**CRITICAL Framing Requirements**:

1. The JSON header MUST end with a closing brace `}`
2. Binary data MUST immediately follow the closing brace `}` with **zero bytes of separation**
3. **NO whitespace or delimiter is allowed** between the JSON header and binary payload
4. The binary size is determined by the `size` field in the JSON header

**Prohibited Format** (will cause parsing failure):
```
{"v":1,"t":"file_data","id":"2b","size":1024}\n<binary>  ❌ WRONG - newline delimiter
{"v":1,"t":"file_data","id":"2b","size":1024} <binary>   ❌ WRONG - space delimiter
```

**Correct Format**:
```
{"v":1,"t":"file_data","id":"2b","size":1024}<binary>    ✓ CORRECT - zero separation
```

**Example - File Download Response**:

```
Header (4 bytes): 0x00 0x00 0x01 0x2C  (length = 300 bytes JSON)
JSON (296 bytes): {"v":1,"t":"file_data","id":"2b","size":1024}
Binary (1024 bytes): <raw file content>
```

**Example - File Upload Request**:

```
Header (4 bytes): 0x00 0x00 0x02 0x00  (length = 512 bytes JSON)
JSON (508 bytes): {"v":1,"t":"file_put","id":"2c","path":"/var/mobile/Documents/new.txt","size":2048}
Binary (2048 bytes): <raw file content>
```

**Implementation Notes**:

1. Read 4-byte length header
2. Read exactly `length` bytes of JSON
3. Parse JSON to determine if binary data follows
4. If `size` field present, read exactly `size` bytes of binary data
5. Binary data is NOT encoded - raw bytes

### 3.3 Message Structure

#### 3.3.1 Base Fields

All messages MUST include:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `v` | integer | Yes | Protocol version (always 1) |
| `t` | string | Yes | Message type |
| `id` | string | Conditional | Request ID (hex string), required for requests |

#### 3.3.2 Request Message

```json
{
  "v": 1,
  "t": "<message_type>",
  "id": "<hex_request_id>",
  "...": "additional fields"
}
```

#### 3.3.3 Response Message - Success

```json
{
  "v": 1,
  "t": "ok",
  "id": "<echoed_request_id>",
  "...": "additional fields"
}
```

#### 3.3.4 Response Message - Error

```json
{
  "v": 1,
  "t": "err",
  "id": "<echoed_request_id>",
  "code": "ERROR_CODE",
  "msg": "Human-readable error description",
  "details": {
    "additional": "context"
  }
}
```

#### 3.3.5 Request Processing Model

**Concurrent Request Multiplexing**:

Requests are multiplexed concurrently on a single connection:

| Property | Description |
|----------|-------------|
| **Multiplexing** | Multiple requests can be in-flight simultaneously |
| **Request ID** | Each request has a unique `id` field for response matching |
| **Concurrent Processing** | Server processes requests concurrently up to pool limits |
| **Out-of-Order Responses** | Responses may arrive in any order; match by `id` field |

**Request Lifecycle**:

```mermaid
sequenceDiagram
    participant Client
    participant Server
    
    Client->>Server: Request A (id=1a)
    Client->>Server: Request B (id=1b)
    Client->>Server: Request C (id=1c)
    
    par Concurrent Processing
        Server->>Server: Process A
        Server->>Server: Process B
        Server->>Server: Process C
    end
    
    Server-->>Client: Response B (id=1b)
    Server-->>Client: Response A (id=1a)
    Server-->>Client: Response C (id=1c)
```

**Concurrency Limits**:

See TDD-5 Section 5.5 for pool-specific limits. Requests exceeding limits are queued or rejected based on configuration.

**Request ID Format**:

- Hexadecimal string (e.g., `"1a"`, `"2b"`, `"ff"`)
- Unique within a connection session
- Sequential generation recommended but not required
- Maximum length: 16 characters

### 3.3 Message Types

#### 3.3.1 Connection Management

| Type | Direction | Description |
|------|-----------|-------------|
| `hello` | Request/Response | Handshake |
| `ping` | Request | Health check |
| `pong` | Response | Health check response |
| `version` | Request/Response | Version query |

#### 3.3.2 HID Control

| Type | Direction | Description |
|------|-----------|-------------|
| `hid` | Request | HID event (key/button) |

#### 3.3.3 Location Simulation

| Type | Direction | Description |
|------|-----------|-------------|
| `location` | Request | Set simulated location |
| `location_stop` | Request | Stop location simulation |

#### 3.3.4 File Operations

| Type | Direction | Description |
|------|-----------|-------------|
| `file_list` | Request/Response | List directory |
| `file_get` | Request/Response | Download file |
| `file_put` | Request/Response | Upload file (no overwrite) |
| `file_put_preview` | Request/Response | Preview upload with overwrite |
| `file_put_confirm` | Request/Response | Execute upload with preview token |
| `file_mkdir` | Request/Response | Create directory |
| `file_delete_preview` | Request/Response | Preview deletion operation |
| `file_delete_confirm` | Request/Response | Execute deletion with preview token |
| `file_rename_preview` | Request/Response | Preview rename/move operation |
| `file_rename_confirm` | Request/Response | Execute rename with preview token |
| `file_upload_preview` | Request/Response | Preview upload operation |
| `file_upload_confirm` | Request/Response | Execute upload with preview token |
| `file_data` | Response | Binary file data header |

#### 3.3.5 Developer Mode

| Type | Direction | Description |
|------|-----------|-------------|
| `devmode` | Request/Response | Developer mode control |

#### 3.3.6 IPA Installation

| Type | Direction | Description |
|------|-----------|-------------|
| `ipa_install_preview` | Request/Response | Preview IPA installation |
| `ipa_install_confirm` | Request/Response | Execute IPA installation with preview token |

### 3.4 Detailed Message Specifications

#### 3.4.1 Handshake

**Authentication Architecture Overview**:

The vphone-mcp system uses a two-layer authentication model:

| Layer | Scope | Mechanism | Documentation |
|-------|-------|-----------|---------------|
| **Layer 1 (MCP)** | AI Client → MCP Server | FastMCP handles authentication | Out of scope for this document |
| **Layer 2 (Bridge)** | MCP Server → vphoned | UDS connection via `hello` handshake | Documented below |

**CRITICAL**: This document only describes Layer 2 (Bridge) authentication. Layer 1 (MCP) authentication is handled by FastMCP and is not described here.

**Request (Host → Bridge)**:
```json
{
  "v": 1,
  "t": "hello",
  "auth": "Bearer <token>"
}
```

**CRITICAL - Handshake ID Requirement**:

The `hello` message is a special case outside the normal request-response pattern:
- `hello` request does NOT require an `id` field
- `hello` response does NOT include an `id` field
- This is the ONLY message type exempt from the `id` requirement

**Authentication Field**:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `auth` | string | Yes | Authentication credential in format `Bearer <token>` |

**Authentication Process**:

1. Client includes `auth` field in `hello` request
2. Server validates the token against configured API token
3. If valid: Server proceeds with normal handshake response
4. If invalid: Server returns `AUTHENTICATION_FAILED` error and closes connection

**Response (Bridge → Host)**:
```json
{
  "v": 1,
  "t": "hello",
  "name": "vphoned",
  "caps": ["hid", "devmode", "file", "location", "ipa_install"],
  "features": ["hid", "location", "file", "devmode", "ipa_install"],
  "min_v": 1,
  "max_v": 1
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

**Session Behavior**:

- Session remains authenticated for the duration of the connection
- **No per-request authentication required after successful handshake**
- Connection must be re-established with new authentication if token changes

**Version Negotiation**:

The hello response includes version range and feature capability fields:

| Field | Type | Description |
|-------|------|-------------|
| `min_v` | integer | Minimum protocol version supported |
| `max_v` | integer | Maximum protocol version supported |
| `features` | array | List of supported feature identifiers |

**Feature Capability Negotiation**:

The `features` array advertises supported capabilities:

| Feature | Description |
|---------|-------------|
| `hid` | HID button/key control |
| `location` | GPS location simulation |
| `file` | File system operations |
| `devmode` | Developer mode control |
| `ipa_install` | IPA installation |

**Version Compatibility Rules**:

1. Client sends its protocol version in `v` field
2. Server responds with its supported version range and features
3. If client version is outside `[min_v, max_v]`, connection is rejected
4. Both parties use the client's version for subsequent communication
5. Client MUST check `features` array to determine available capabilities

**Version Mismatch Handling**:

```json
// If client version is incompatible
{
  "v": 1,
  "t": "err",
  "code": "VERSION_MISMATCH",
  "msg": "Client version 2 not in supported range [1, 1]",
  "details": {
    "client_version": 2,
    "server_min_version": 1,
    "server_max_version": 1
  }
}
```

**Backward Compatibility**:

- Servers MUST support all versions from `min_v` to `max_v`
- Clients SHOULD use the highest version they support that falls within server's range
- If no compatible version exists, connection MUST be rejected

**Unknown Field Handling**:

- Receivers MUST ignore unknown fields in any message
- Unknown fields MUST NOT cause errors or connection termination
- This enables forward compatibility with protocol extensions

**Deprecation Policy**:

- Features are deprecated for a minimum of 2 protocol versions before removal
- Deprecated features are announced in the `deprecated_features` array in hello response
- Clients SHOULD warn when using deprecated features
- After deprecation window, feature may be removed without notice

```json
// Example hello response with deprecated features
{
  "v": 1,
  "t": "hello",
  "name": "vphoned",
  "features": ["hid", "location", "file", "devmode", "ipa_install"],
  "deprecated_features": ["legacy_hid_format"],
  "min_v": 1,
  "max_v": 1
}
```

#### 3.4.2 HID Event

**Request**:
```json
{
  "v": 1,
  "t": "hid",
  "id": "1a",
  "page": 12,
  "usage": 64,
  "down": true
}
```

**Fields**:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `page` | integer | Yes | HID usage page (e.g., 0x0C = 12) |
| `usage` | integer | Yes | HID usage code (e.g., 0x40 = 64) |
| `down` | boolean | No | Key state: `true` = down, `false` = up, omitted = press |

**Response**:
```json
{
  "v": 1,
  "t": "ok",
  "id": "1a"
}
```

#### 3.4.3 Location Simulation

**Request**:
```json
{
  "v": 1,
  "t": "location",
  "id": "1b",
  "lat": 43.6532,
  "lon": -79.3832,
  "alt": 76.0,
  "hacc": 5.0,
  "vacc": 10.0,
  "speed": 0.0,
  "course": 0.0,
  "ts": 1709834567.89
}
```

**Fields**:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `lat` | float | Yes | Latitude (-90 to 90) |
| `lon` | float | Yes | Longitude (-180 to 180) |
| `alt` | float | Yes | Altitude in meters |
| `hacc` | float | Yes | Horizontal accuracy in meters |
| `vacc` | float | Yes | Vertical accuracy in meters |
| `speed` | float | Yes | Speed in m/s |
| `course` | float | Yes | Course in degrees (0-360) |
| `ts` | float | Yes | Timestamp (Unix epoch) |

**Stop Location**:
```json
{
  "v": 1,
  "t": "location_stop",
  "id": "1c"
}
```

#### 3.4.4 File Operations

**List Directory**:
```json
// Request
{
  "v": 1,
  "t": "file_list",
  "id": "2a",
  "path": "/var/mobile/Documents"
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2a",
  "entries": [
    {"name": "file.txt", "is_dir": false, "size": 1024},
    {"name": "folder", "is_dir": true, "size": 0}
  ]
}
```

**Download File**:
```json
// Request
{
  "v": 1,
  "t": "file_get",
  "id": "2b",
  "path": "/var/mobile/Documents/file.txt"
}

// Response Header
{
  "v": 1,
  "t": "file_data",
  "id": "2b",
  "size": 1024
}
// Followed by 1024 bytes of raw binary data
```

**Upload File**:
```json
// Request Header
{
  "v": 1,
  "t": "file_put",
  "id": "2c",
  "path": "/var/mobile/Documents/new.txt",
  "size": 2048,
  "perm": "644"
}
// Followed by 2048 bytes of raw binary data

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2c"
}
```

**Create Directory**:
```json
{
  "v": 1,
  "t": "file_mkdir",
  "id": "2d",
  "path": "/var/mobile/Documents/newdir"
}
```

**Delete Preview**:
```json
// Request
{
  "v": 1,
  "t": "file_delete_preview",
  "id": "2e",
  "path": "/var/mobile/Documents/old_folder"
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2e",
  "would_delete": [
    "/var/mobile/Documents/old_folder",
    "/var/mobile/Documents/old_folder/file1.txt",
    "/var/mobile/Documents/old_folder/file2.txt"
  ],
  "affected_count": 3,
  "affected_size": 524288,
  "preview_token": "tok_abc123...",
  "token_expires": 1709834867.0
}
```

**Delete Confirm**:
```json
// Request
{
  "v": 1,
  "t": "file_delete_confirm",
  "id": "2f",
  "path": "/var/mobile/Documents/old_folder",
  "preview_token": "tok_abc123...",
  "confirm": true
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2f",
  "deleted": true,
  "deleted_count": 3,
  "freed_size": 524288
}
```

**Rename Preview**:
```json
// Request
{
  "v": 1,
  "t": "file_rename_preview",
  "id": "2g",
  "from": "/var/mobile/Documents/old.txt",
  "to": "/var/mobile/Documents/new.txt"
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2g",
  "would_overwrite": false,
  "affected_files": [
    "/var/mobile/Documents/old.txt"
  ],
  "preview_token": "tok_def456...",
  "token_expires": 1709834867.0
}
```

**Rename Confirm**:
```json
// Request
{
  "v": 1,
  "t": "file_rename_confirm",
  "id": "2h",
  "from": "/var/mobile/Documents/old.txt",
  "to": "/var/mobile/Documents/new.txt",
  "preview_token": "tok_def456...",
  "confirm": true
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2h",
  "renamed": true
}
```

**Upload Preview**:
```json
// Request
{
  "v": 1,
  "t": "file_upload_preview",
  "id": "2i",
  "path": "/var/mobile/Documents/new.txt",
  "size": 2048
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2i",
  "would_overwrite": false,
  "available_space": 1073741824,
  "preview_token": "tok_ghi789...",
  "token_expires": 1709834867.0
}
```

**Upload Confirm**:
```json
// Request Header
{
  "v": 1,
  "t": "file_upload_confirm",
  "id": "2j",
  "path": "/var/mobile/Documents/new.txt",
  "size": 2048,
  "perm": "644",
  "preview_token": "tok_ghi789..."
}
// Followed by 2048 bytes of raw binary data

// Response
{
  "v": 1,
  "t": "ok",
  "id": "2j",
  "uploaded": true,
  "size": 2048
}
```

#### 3.4.5 Developer Mode

**Status Query**:
```json
// Request
{
  "v": 1,
  "t": "devmode",
  "id": "3a",
  "action": "status"
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "3a",
  "enabled": true
}
```

**Enable**:
```json
// Request
{
  "v": 1,
  "t": "devmode",
  "id": "3b",
  "action": "enable"
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "3b",
  "already_enabled": false,
  "msg": "developer mode armed, reboot to activate"
}
```

#### 3.4.6 IPA Installation

```json
// Request
{
  "v": 1,
  "t": "ipa_install",
  "id": "4a",
  "path": "/var/mobile/Documents/app.ipa",
  "registration": "User",
  "cert_path": "/var/mobile/Documents/cert.p12"
}

// Response
{
  "v": 1,
  "t": "ok",
  "id": "4a",
  "msg": "Installed app.ipa"
}
```

### 3.5 Structured Error Codes

Errors are conveyed through the `err` message type with a structured `code` field and optional `details` object.

#### 3.5.1 Error Response Format

```json
{
  "v": 1,
  "t": "err",
  "id": "<echoed_request_id>",
  "code": "ERROR_CODE_ENUM",
  "msg": "Human-readable description",
  "details": {
    "field": "value",
    "retry_after": 30
  }
}
```

#### 3.5.2 Error Code Enumeration

**Connection Errors**:

| Code | HTTP Equivalent | Description |
|------|-----------------|-------------|
| `NOT_CONNECTED` | 503 | No active connection to vphoned |
| `CONNECTION_TIMEOUT` | 504 | Connection attempt timed out |
| `CONNECTION_LOST` | 503 | Connection lost during request |
| `CONNECTION_UNAVAILABLE` | 503 | Bridge is reconnecting, try again later |
| `HANDSHAKE_FAILED` | 502 | Protocol handshake failed |

**Request Errors**:

| Code | HTTP Equivalent | Description |
|------|-----------------|-------------|
| `REQUEST_TIMEOUT` | 504 | No response within timeout period |
| `REQUEST_CANCELLED` | 499 | Request cancelled by client or disconnect |
| `PROTOCOL_ERROR` | 400 | Malformed message or protocol violation |
| `UNKNOWN_TYPE` | 400 | Unknown message type |
| `INVALID_PARAMS` | 400 | Invalid or missing parameters |
| `CONCURRENCY_LIMIT_EXCEEDED` | 429 | Too many concurrent operations |

**Version Errors**:

| Code | HTTP Equivalent | Description |
|------|-----------------|-------------|
| `VERSION_MISMATCH` | 400 | Incompatible protocol version |
| `VERSION_TOO_OLD` | 400 | Client version below minimum supported |
| `VERSION_TOO_NEW` | 400 | Client version above maximum supported |

**Security Errors**:

| Code | HTTP Equivalent | Description |
|------|-----------------|-------------|
| `AUTHENTICATION_FAILED` | 401 | Authentication failed during handshake |
| `UNAUTHORIZED` | 401 | Missing or invalid authentication |
| `SESSION_EXPIRED` | 401 | Session has expired |
| `RATE_LIMIT_EXCEEDED` | 429 | Rate limit exceeded |
| `SIGNATURE_INVALID` | 403 | Invalid operation signature |
| `SIGNATURE_EXPIRED` | 403 | Operation signature too old |

**File System Errors**:

| Code | HTTP Equivalent | Description |
|------|-----------------|-------------|
| `FORBIDDEN_PATH` | 403 | Access to path is blocked by security policy |
| `PATH_TRAVERSAL_DETECTED` | 403 | Path traversal attempt detected |
| `SYMLINK_DETECTED` | 403 | Path is a symlink, requires follow_symlinks |
| `SYMLINK_FORBIDDEN` | 403 | Symlink target is in restricted area |
| `FILE_TOO_LARGE` | 413 | File exceeds maximum allowed size |
| `FILE_NOT_FOUND` | 404 | File or directory not found |
| `PREVIEW_REQUIRED` | 400 | Destructive operation requires preview first |
| `PREVIEW_TOKEN_INVALID` | 400 | Preview token is invalid or expired |
| `CONFIRMATION_REQUIRED` | 400 | Destructive operation requires explicit confirmation |

**Guest Errors**:

| Code | HTTP Equivalent | Description |
|------|-----------------|-------------|
| `XPC_NOT_AVAILABLE` | 503 | Developer mode XPC unavailable |
| `DEVMODE_ARM_FAILED` | 500 | Could not enable developer mode |
| `IPA_INSTALL_FAILED` | 500 | IPA installation failed |

#### 3.5.3 Error Details Object

The `details` object provides additional context:

**Rate Limit Exceeded**:
```json
{
  "code": "RATE_LIMIT_EXCEEDED",
  "msg": "Rate limit exceeded for file operations",
  "details": {
    "category": "file",
    "limit": 20,
    "window_seconds": 60,
    "retry_after": 45
  }
}
```

**Path Forbidden**:
```json
{
  "code": "FORBIDDEN_PATH",
  "msg": "Access to path is blocked by security policy",
  "details": {
    "path": "/var/Keychains",
    "reason": "blacklist",
    "allowed_paths": ["/var/mobile/Documents", "/var/mobile/Media/DCIM"]
  }
}
```

**Version Mismatch**:
```json
{
  "code": "VERSION_MISMATCH",
  "msg": "Incompatible protocol version",
  "details": {
    "client_version": 2,
    "server_min_version": 1,
    "server_max_version": 1
  }
}
```

### 3.6 Timeout Configuration

| Operation Type | Timeout | Operations |
|----------------|---------|------------|
| Default | 10 seconds | `ping`, `hid`, `location`, `location_stop` |
| Slow | 30 seconds | `devmode`, `file_list`, `file_mkdir`, `file_delete_preview`, `file_delete_confirm`, `file_rename_preview`, `file_rename_confirm`, `file_upload_preview`, `file_upload_confirm` |
| Transfer | 180 seconds | `file_get`, `file_put`, `ipa_install` |

### 3.7 Chunked File Transfer

#### 3.7.1 Chunked Download

For files larger than 3 MB, use chunked download with offset/length parameters:

```json
// Request first chunk
{
  "v": 1,
  "t": "file_get",
  "id": "c1",
  "path": "/var/mobile/Documents/large.db",
  "offset": 0,
  "length": 2097152
}

// Response with chunk info
{
  "v": 1,
  "t": "file_data",
  "id": "c1",
  "size": 2097152,
  "chunk_info": {
    "offset": 0,
    "length": 2097152,
    "total_size": 10485760
  }
}
// Followed by 2 MB of binary data
```

#### 3.7.2 Chunked Upload (Out of Scope)

Rationale:
- Adds protocol complexity
- Requires guest-side reassembly logic
- Most uploads fit within single message limit (4 MB)

Future versions may add:
- Multiple `file_upload_confirm` calls with same `upload_id`
- Final chunk marker with `final: true`
- Guest-side reassembly when final chunk received

For large uploads, use the recovery_path mechanism documented in TDD-4.
