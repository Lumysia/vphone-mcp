## 4. FastMCP Tool Schema Definition

### 4.1 Design Principles

1. **One Tool Per Action**: Each vphoned command maps to a discrete FastMCP tool
2. **Strict Typing**: All inputs/outputs use Pydantic models with Enums
3. **Descriptive Documentation**: Tool descriptions enable AI agent understanding
4. **Error Propagation**: Errors surface as structured exceptions

#### 4.1.1 Tool Categories

Tools are organized into two categories:

| Category | Description | Examples |
|----------|-------------|----------|
| **Core Tools** | Direct mapping to protocol operations | `vphone_hid_press`, `vphone_file_list`, `vphone_set_location` |
| **Convenience Tools** | First-class MCP tools that wrap core tools with predefined parameters | `vphone_home`, `vphone_power`, `vphone_volume_up`, `vphone_volume_down` |

**Convenience Tools Status**:
- Convenience tools are **first-class MCP tools**, not second-class wrappers
- They internally call `vphone_hid_press` with predefined parameters
- They appear alongside core tools in tool listings
- They provide agent-friendly shortcuts for common operations

### 4.2 Enumerations

#### 4.2.1 HIDUsagePage

```python
class HIDUsagePage(IntEnum):
    """HID Usage Page identifiers."""
    CONSUMER = 0x0C  # Consumer Page (hardware buttons)
    KEYBOARD = 0x07  # Keyboard/Keypad Page
```

#### 4.2.2 HIDUsage

```python
class HIDUsage(IntEnum):
    """HID Usage codes for Consumer Page (0x0C)."""
    HOME = 0x40      # Home button
    POWER = 0x30     # Power button
    VOLUME_UP = 0xE9 # Volume up
    VOLUME_DOWN = 0xEA # Volume down
```

#### 4.2.3 HIDPage (Agent-Safe Abstraction)

For AI agent convenience, named HID page constants are provided:

```python
class HIDPage(IntEnum):
    """Named HID page constants for agent-friendly usage."""
    CONSUMER = 0x0C  # Consumer Page - hardware buttons
    KEYBOARD = 0x07  # Keyboard/Keypad Page
```

**Usage**: Agents should use `HIDPage.CONSUMER` instead of raw integer `12`.

#### 4.2.3 ConnectionStatus

```python
class ConnectionStatus(Enum):
    """Connection state machine states."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"
```

#### 4.2.4 DeveloperModeAction

```python
class DeveloperModeAction(Enum):
    """Developer mode action types."""
    STATUS = "status"
    ENABLE = "enable"
```

#### 4.2.5 IPARegistration

```python
class IPARegistration(Enum):
    """IPA installation registration types."""
    USER = "User"
    SYSTEM = "System"
```

### 4.3 Pydantic Models

#### 4.3.1 HID Input Models

**CRITICAL**: HID input models use enum types for strict type safety. Tools accept enum values and internally convert to integers for protocol transmission.

```python
class HIDPressInput(BaseModel):
    """Input for HID button press (press and release)."""
    page: HIDPage = Field(description="HID usage page (e.g., HIDPage.CONSUMER)")
    usage: HIDUsage = Field(description="HID usage code (e.g., HIDUsage.HOME)")

class HIDKeyInput(BaseModel):
    """Input for HID key down/up event."""
    page: HIDPage = Field(description="HID usage page")
    usage: HIDUsage = Field(description="HID usage code")
    down: bool = Field(description="True for key down, False for key up")
```

**Enum-to-Integer Conversion**:

The MCP layer converts enum values to integers before sending to the bridge:

```python
# Internal conversion in tool implementation
def vphone_hid_press(page: HIDPage, usage: HIDUsage):
    protocol_message = {
        "v": 1,
        "t": "hid",
        "id": generate_id(),
        "page": int(page),      # HIDPage.CONSUMER -> 12
        "usage": int(usage)     # HIDUsage.HOME -> 64
    }
```

#### 4.3.2 Location Input Models

**Boundary Conditions**: All numeric fields have explicit bounds to prevent invalid data.

```python
class LocationInput(BaseModel):
    """Input for location simulation with boundary validation."""
    latitude: float = Field(ge=-90, le=90, description="Latitude in degrees")
    longitude: float = Field(ge=-180, le=180, description="Longitude in degrees")
    altitude: float = Field(ge=-500, le=10000, description="Altitude in meters (-500 to 10000)")
    horizontal_accuracy: float = Field(ge=0, le=10000, default=5.0, description="Horizontal accuracy in meters (0 to 10000)")
    vertical_accuracy: float = Field(ge=0, le=10000, default=10.0, description="Vertical accuracy in meters (0 to 10000)")
    speed: float = Field(ge=0, le=1000, default=0.0, description="Speed in meters per second (0 to 1000)")
    course: float = Field(ge=0, lt=360, default=0.0, description="Course in degrees (0 inclusive to 360 exclusive)")
```

**Boundary Validation Table**:

| Field | Min | Max | Unit | Rationale |
|-------|-----|-----|------|-----------|
| `latitude` | -90 | 90 | degrees | Valid GPS latitude range |
| `longitude` | -180 | 180 | degrees | Valid GPS longitude range |
| `altitude` | -500 | 10000 | meters | Dead Sea to aircraft altitude |
| `horizontal_accuracy` | 0 | 10000 | meters | Reasonable GPS accuracy |
| `vertical_accuracy` | 0 | 10000 | meters | Reasonable GPS accuracy |
| `speed` | 0 | 1000 | m/s | Up to 3600 km/h |
| `course` | 0 | <360 | degrees | Full compass range (360° equals 0°, avoiding ambiguity) |

#### 4.3.3 File Operation Models

```python
class FileListInput(BaseModel):
    """Input for listing directory contents."""
    path: str = Field(description="Absolute path to directory")

class FileEntry(BaseModel):
    """A file or directory entry."""
    name: str
    is_dir: bool
    size: int

class FileListOutput(BaseModel):
    """Output from listing directory."""
    entries: list[FileEntry]

class FileEncoding(str, Enum):
    """File content encoding options."""
    BASE64 = "base64"
    HEX = "hex"
    METADATA_ONLY = "metadata_only"

class FileGetInput(BaseModel):
    """Input for downloading a file."""
    path: str = Field(description="Absolute path to file")
    include_content: bool = Field(default=False, description="Return file content or metadata only")
    encoding: FileEncoding = Field(default=FileEncoding.METADATA_ONLY, description="Content encoding format")
    max_size_mb: float = Field(default=3.0, description="Maximum file size in MB to download (default 3 MB, under 4 MB protocol limit)")
    follow_symlinks: bool = Field(default=False, description="Resolve symlinks on guest side")
    offset: int = Field(default=0, ge=0, description="Byte offset for chunked transfer (0 = start of file)")
    length: int = Field(default=0, ge=0, description="Number of bytes to read (0 = entire file)")

class FileMetadata(BaseModel):
    """File metadata without content."""
    name: str
    path: str
    size: int
    is_dir: bool
    mtime: float
    mime_type: str | None
    truncated: bool = False

class FileGetOutput(BaseModel):
    """Output from downloading a file."""
    metadata: FileMetadata
    content: str | None = None  # Base64 or hex encoded, None if metadata_only
    size_warning: str | None = None  # Warning if file was truncated
    chunk_info: dict | None = None  # {"offset": 0, "length": 1024, "total_size": 5000} for chunked transfers

class FilePutInput(BaseModel):
    """Input for uploading a file without overwrite."""
    path: str = Field(description="Destination absolute path")
    content_base64: str = Field(description="File content encoded as base64")
    permissions: str = Field(default="644", description="Unix permissions (octal string)")

class FilePutPreviewInput(BaseModel):
    """Input for previewing a file upload with overwrite."""
    path: str = Field(description="Destination absolute path")
    size: int = Field(description="Size of file to upload in bytes")
    overwrite: bool = Field(default=True, description="Allow overwriting existing file")

class FilePutPreviewOutput(BaseModel):
    """Output from upload preview."""
    path: str
    would_overwrite: bool = Field(description="True if destination exists")
    available_space: int = Field(description="Available space on device")
    preview_token: str = Field(description="Token for actual upload")
    token_expires: float = Field(description="Unix timestamp when token expires (5 minutes)")

class FilePutConfirmInput(BaseModel):
    """Input for executing file upload with overwrite."""
    path: str = Field(description="Destination absolute path")
    content_base64: str = Field(description="File content encoded as base64")
    permissions: str = Field(default="644", description="Unix permissions (octal string)")
    preview_token: str = Field(description="Token from vphone_file_put_preview (required)")
    confirm: bool = Field(default=True, description="Explicit confirmation required")

class FileMkdirInput(BaseModel):
    """Input for creating a directory."""
    path: str = Field(description="Absolute path for new directory")
    parents: bool = Field(default=False, description="Create parent directories if needed (like mkdir -p)")
    exist_ok: bool = Field(default=False, description="Do not error if directory already exists")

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

class FileDeleteInput(BaseModel):
    """Input for deleting a file or directory."""
    path: str = Field(description="Absolute path to delete")
    preview_token: str = Field(description="Token from vphone_file_delete_preview (required)")
    confirm: bool = Field(default=True, description="Explicit confirmation required for deletion")
    dry_run: bool = Field(default=True, description="Preview operation without executing - default is TRUE")

class FileRenamePreviewInput(BaseModel):
    """Input for previewing a rename/move operation."""
    from_path: str = Field(description="Source absolute path")
    to_path: str = Field(description="Destination absolute path")

class FileRenamePreviewOutput(BaseModel):
    """Output from rename preview."""
    from_path: str
    to_path: str
    would_overwrite: bool  # True if destination exists
    affected_files: list[str]  # Files that would be moved
    preview_token: str  # Token for actual rename
    token_expires: float  # Unix timestamp when token expires (5 minutes)

class FileRenameInput(BaseModel):
    """Input for renaming/moving a file or directory."""
    from_path: str = Field(description="Source absolute path")
    to_path: str = Field(description="Destination absolute path")
    overwrite: bool = Field(default=False, description="Allow overwriting destination if it exists")
    confirm: bool = Field(default=True, description="Explicit confirmation for overwrite")
    dry_run: bool = Field(default=True, description="Preview operation without executing - default is TRUE")

class FileUploadPreviewInput(BaseModel):
    """Input for previewing a file upload."""
    path: str = Field(description="Destination absolute path")
    size: int = Field(description="Size of file to upload in bytes")

class FileUploadPreviewOutput(BaseModel):
    """Output from upload preview."""
    path: str
    would_overwrite: bool  # True if destination exists
    available_space: int  # Available space on device
    preview_token: str  # Token for actual upload
    token_expires: float  # Unix timestamp when token expires (5 minutes)

class ScreenshotMetadataInput(BaseModel):
    """Input for getting screenshot metadata only."""
    path: str = Field(description="Path to screenshot file")

class ScreenshotMetadata(BaseModel):
    """Screenshot metadata without image content."""
    path: str
    width: int
    height: int
    format: str  # PNG, JPEG, HEIC
    size_bytes: int
    mtime: float
```

#### 4.3.4 Developer Mode Models

```python
class DevModeInput(BaseModel):
    """Input for developer mode operations."""
    action: DeveloperModeAction = Field(description="Action to perform")

class DevModeStatusOutput(BaseModel):
    """Output from developer mode status query."""
    enabled: bool

class DevModeEnableOutput(BaseModel):
    """Output from developer mode enable action."""
    already_enabled: bool
    message: str
```

#### 4.3.5 IPA Installation Models

**CRITICAL**: IPA installation requires a two-step preview/confirm flow for security.

```python
class IPAInstallPreviewInput(BaseModel):
    """Input for previewing IPA installation."""
    ipa_path: str = Field(description="Remote path to IPA file on guest")
    registration: IPARegistration = Field(default=IPARegistration.USER)
    cert_path: str | None = Field(default=None, description="Optional signing certificate path")

class IPAInstallPreviewOutput(BaseModel):
    """Output from IPA installation preview."""
    ipa_path: str
    app_name: str
    bundle_id: str
    version: str
    size_bytes: int
    would_overwrite: bool = Field(default=False, description="True if app already installed")
    preview_token: str = Field(description="Token required for actual installation")
    token_expires: float = Field(description="Unix timestamp when token expires (5 minutes)")

class IPAInstallConfirmInput(BaseModel):
    """Input for executing IPA installation."""
    ipa_path: str = Field(description="Remote path to IPA file on guest")
    preview_token: str = Field(description="Token from vphone_ipa_install_preview (required)")
    registration: IPARegistration = Field(default=IPARegistration.USER)
    cert_path: str | None = Field(default=None, description="Optional signing certificate path")
    confirm: bool = Field(default=True, description="Explicit confirmation required")

class IPAInstallOutput(BaseModel):
    """Output from IPA installation."""
    message: str
    bundle_id: str | None = Field(default=None, description="Installed app bundle ID")
    install_path: str | None = Field(default=None, description="Installation path on guest")
```

#### 4.3.6 Connection Models

```python
class ConnectionInfo(BaseModel):
    """Information about the current connection."""
    status: ConnectionStatus
    guest_name: str | None
    capabilities: list[str]
```

### 4.4 FastMCP Tool Definitions

#### 4.4.1 Connection Tools

| Tool Name | Description | Input | Output |
|-----------|-------------|-------|--------|
| `vphone_connect` | Establish connection to vphone bridge | None | ConnectionInfo |
| `vphone_disconnect` | Gracefully disconnect from bridge | None | None |
| `vphone_status` | Query current connection status | None | ConnectionInfo |
| `vphone_ping` | Send health check to guest | None | None |
| `vphone_version` | Query guest daemon version | None | str |

#### 4.4.2 HID Tools

| Tool Name | Description | Input | Output |
|-----------|-------------|-------|--------|
| `vphone_hid_press` | Press and release a button/key | HIDPressInput | None |
| `vphone_hid_down` | Send key/button down event | HIDKeyInput | None |
| `vphone_hid_up` | Send key/button up event | HIDKeyInput | None |
| `vphone_home` | Press home button | None | None |
| `vphone_power` | Press power button | None | None |
| `vphone_volume_up` | Press volume up button | None | None |
| `vphone_volume_down` | Press volume down button | None | None |

#### 4.4.3 Location Tools

| Tool Name | Description | Input | Output |
|-----------|-------------|-------|--------|
| `vphone_set_location` | Simulate GPS location | LocationInput | None |
| `vphone_stop_location` | Stop location simulation | None | None |

#### 4.4.4 File Tools

| Tool Name | Description | Input | Output |
|-----------|-------------|-------|--------|
| `vphone_file_list` | List directory contents | FileListInput | FileListOutput |
| `vphone_file_download` | Download file from guest | FileGetInput | FileGetOutput |
| `vphone_file_upload` | Upload file to guest (no overwrite) | FilePutInput | FilePutOutput |
| `vphone_file_put_preview` | Preview upload with overwrite | FilePutPreviewInput | FilePutPreviewOutput |
| `vphone_file_put_confirm` | Execute upload with overwrite | FilePutConfirmInput | FilePutOutput |
| `vphone_file_upload_preview` | Preview upload operation | FileUploadPreviewInput | FileUploadPreviewOutput |
| `vphone_file_mkdir` | Create directory | FileMkdirInput | FileMkdirOutput |
| `vphone_file_delete_preview` | Preview deletion operation | FileDeletePreviewInput | FileDeletePreviewOutput |
| `vphone_file_delete` | Delete file or directory | FileDeleteInput | FileDeleteOutput |
| `vphone_file_rename_preview` | Preview rename/move operation | FileRenamePreviewInput | FileRenamePreviewOutput |
| `vphone_file_rename` | Rename or move file | FileRenameInput | FileRenameOutput |
| `vphone_screenshot_metadata` | Get screenshot metadata only | ScreenshotMetadataInput | ScreenshotMetadata |

**Note**: `vphone_file_upload` is for uploads without overwrite. For uploads that may overwrite existing files, use the two-step `vphone_file_put_preview` + `vphone_file_put_confirm` flow.

#### 4.4.5 Developer Mode Tools

| Tool Name | Description | Input | Output |
|-----------|-------------|-------|--------|
| `vphone_devmode_status` | Query developer mode status | None | DevModeStatusOutput |
| `vphone_devmode_enable` | Enable developer mode | None | DevModeEnableOutput |

#### 4.4.6 IPA Tools

| Tool Name | Description | Input | Output |
|-----------|-------------|-------|--------|
| `vphone_ipa_install_preview` | Preview IPA installation | IPAInstallPreviewInput | IPAInstallPreviewOutput |
| `vphone_ipa_install_confirm` | Execute IPA installation with preview token | IPAInstallConfirmInput | IPAInstallOutput |

### 4.5 Structured Tool Outputs

All tool outputs use strongly-typed generic models for type safety:

#### 4.5.1 Generic Result Model

```python
from typing import Generic, TypeVar

T = TypeVar('T')

class VPhoneResult(BaseModel, Generic[T]):
    """Generic result wrapper for all tool outputs."""
    success: bool = Field(description="Whether the operation succeeded")
    data: T | None = Field(default=None, description="Typed operation result data")
    error: ErrorInfo | None = Field(default=None, description="Error information if failed")

class ErrorInfo(BaseModel):
    """Structured error information."""
    code: str = Field(description="Error code from protocol")
    message: str = Field(description="Human-readable error message")
    details: dict | None = Field(default=None, description="Additional error context")
```

#### 4.5.2 Typed Output Models

Each tool specifies its result type explicitly:

```python
# File List Result
class FileListData(BaseModel):
    """Typed result data for file_list."""
    entries: list[FileEntry]

# Result type: VPhoneResult[FileListData]

# File Get Result
class FileGetData(BaseModel):
    """Typed result data for file_get."""
    metadata: FileMetadata
    content: str | None = None  # Base64 or hex encoded
    chunk_info: dict | None = None

# Result type: VPhoneResult[FileGetData]

# File Delete Preview Result
class FileDeletePreviewData(BaseModel):
    """Typed result data for file_delete_preview."""
    path: str
    would_delete: list[str]
    affected_count: int
    affected_size: int
    preview_token: str
    token_expires: float

# Result type: VPhoneResult[FileDeletePreviewData]

# File Delete Confirm Result
class FileDeleteConfirmData(BaseModel):
    """Typed result data for file_delete_confirm."""
    path: str
    deleted: bool
    deleted_count: int
    freed_size: int

# Result type: VPhoneResult[FileDeleteConfirmData]

# File Upload Preview Result
class FileUploadPreviewData(BaseModel):
    """Typed result data for file_upload_preview."""
    path: str
    would_overwrite: bool
    available_space: int
    preview_token: str
    token_expires: float

# Result type: VPhoneResult[FileUploadPreviewData]

# File Upload Confirm Result
class FileUploadConfirmData(BaseModel):
    """Typed result data for file_upload_confirm."""
    path: str
    uploaded: bool
    size: int

# Result type: VPhoneResult[FileUploadConfirmData]

# Connection Info Result
class ConnectionInfoData(BaseModel):
    """Typed result data for connection status."""
    status: ConnectionStatus
    guest_name: str | None
    capabilities: list[str]

# Result type: VPhoneResult[ConnectionInfoData]
```

#### 4.5.3 Legacy Output Models (Deprecated)

The following models are retained for backward compatibility but should be migrated to `VPhoneResult[T]`:

```python
class FilePutOutput(BaseModel):
    """Output from file upload."""
    success: bool
    data: dict  # {"path": "/var/mobile/Documents/file.txt", "size": 1024}
    error: ErrorInfo | None = None

class FileMkdirOutput(BaseModel):
    """Output from directory creation."""
    success: bool
    data: dict  # {"path": "/var/mobile/Documents/newdir", "created": true}
    error: ErrorInfo | None = None

class FileDeleteOutput(BaseModel):
    """Output from file deletion."""
    success: bool
    data: dict  # {"path": "/var/mobile/Documents/old.txt", "deleted": true}
    error: ErrorInfo | None = None

class FileRenameOutput(BaseModel):
    """Output from file rename."""
    success: bool
    data: dict  # {"from": "/old/path", "to": "/new/path", "moved": true}
    error: ErrorInfo | None = None
```

### 4.6 Large File Transfer Protocol

For files larger than 3 MB, use chunked transfer:

#### 4.6.1 Chunked Download

```python
# Download large file in chunks
chunk_size = 2 * 1024 * 1024  # 2 MB chunks
offset = 0
total_size = file_metadata.size

while offset < total_size:
    result = vphone_file_download(
        path="/var/mobile/Documents/large.db",
        offset=offset,
        length=chunk_size,
        include_content=True
    )
    # Process chunk
    offset += len(result.content)
```

#### 4.6.2 Chunked Upload

For files larger than 3 MB, the `recovery_path` mechanism is a last resort. Primary approach:

1. Split file into chunks on host
2. Upload chunks sequentially
3. Reassemble on guest (requires custom script)

**Note**: The `recovery_path` fallback is for emergency recovery only, not primary transfer.

### 4.7 Tool Descriptions (AI-Optimized)

```
vphone_hid_press:
    Simulate a hardware button press on the virtual iPhone.
    The button is pressed and released after a short delay (100ms).
    Use this for single button actions like Home or Power.
    
    Common button combinations:
    - Home button: page=HIDPage.CONSUMER, usage=HIDUsage.HOME
    - Power button: page=HIDPage.CONSUMER, usage=HIDUsage.POWER
    - Volume up: page=HIDPage.CONSUMER, usage=HIDUsage.VOLUME_UP
    - Volume down: page=HIDPage.CONSUMER, usage=HIDUsage.VOLUME_DOWN

vphone_home:
    Convenience tool to press the home button.
    No parameters required.

vphone_power:
    Convenience tool to press the power button.
    No parameters required.

vphone_set_location:
    Simulate a GPS location on the virtual iPhone.
    All location parameters must be provided for a valid fix.
    The simulation persists until vphone_stop_location is called.
    
    Example coordinates for Toronto:
    - latitude: 43.6532
    - longitude: -79.3832
    - altitude: 76.0

vphone_file_list:
    List contents of a directory on the guest filesystem.
    Returns file names, types (file/directory), and sizes.
    Use absolute paths starting from root (/).

vphone_file_delete_preview:
    REQUIRED before vphone_file_delete.
    Preview what would be deleted and get a preview_token.
    The preview_token is required for the actual deletion.

vphone_file_delete:
    Delete a file or directory. Requires preview_token from vphone_file_delete_preview.
    Default dry_run=True prevents accidental deletion.

vphone_file_rename_preview:
    Preview a rename/move operation before executing.
    Shows if destination exists and would be overwritten.

vphone_file_upload:
    Upload a file to the guest filesystem.
    Default dry_run=True prevents accidental overwrites.
    Use overwrite=True and confirm_overwrite=True to overwrite existing files.

vphone_ipa_install:
    Install an iOS application package (.ipa) on the guest.
    The IPA must already be present on the guest filesystem.
    Use vphone_file_upload to transfer the IPA first.
```

### 4.8 Convenience Tools

For agent-friendly usage, convenience tools wrap common operations:

| Tool Name | Description | Implementation |
|-----------|-------------|----------------|
| `vphone_home` | Press home button | `vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)` |
| `vphone_power` | Press power button | `vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.POWER)` |
| `vphone_volume_up` | Press volume up | `vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.VOLUME_UP)` |
| `vphone_volume_down` | Press volume down | `vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.VOLUME_DOWN)` |
