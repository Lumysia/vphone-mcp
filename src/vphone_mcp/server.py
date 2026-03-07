"""
FastMCP server for vphone bridge communication.
Exposes MCP tools for iOS simulator control.
"""

import time

from fastmcp import FastMCP
from pydantic import Field

from vphone_mcp.bridge.client import BridgeClient
from vphone_mcp.models.enums import (
    MessageType,
    ConnectionState,
    HIDPage,
    HIDUsage,
    ErrorCode,
    FileType,
    FileEncoding,
    DeveloperModeAction,
    IPARegistration,
)
from vphone_mcp.models.outputs import (
    ConnectOutput,
    StatusOutput,
    PingOutput,
    VersionOutput,
    HIDPressOutput,
    HIDKeyOutput,
    HomeOutput,
    PowerOutput,
    VolumeOutput,
    SetLocationOutput,
    StopLocationOutput,
    FileInfo,
    FileListOutput,
    FileMetadata,
    FileGetOutput,
    FileMkdirOutput,
    FilePutOutput,
    FileDeletePreviewOutput,
    FileDeleteConfirmOutput,
    FileRenamePreviewOutput,
    FileRenameConfirmOutput,
    DevModeStatusOutput,
    DevModeEnableOutput,
    IPAInstallPreviewOutput,
    IPAInstallConfirmOutput,
)
from vphone_mcp.errors.exceptions import (
    NotConnectedError,
    ConnectionUnavailableError,
    ConnectionError,
    VPhoneError,
    PathSecurityError,
)
from vphone_mcp.security.path_validator import PathValidator
from vphone_mcp.security.token_manager import PreviewTokenManager


mcp = FastMCP("vphone-mcp")

_client: BridgeClient | None = None
_token_manager: PreviewTokenManager | None = None


def _get_client() -> BridgeClient:
    """Get or create the bridge client."""
    global _client
    if _client is None:
        _client = BridgeClient()
    return _client


def _get_token_manager() -> PreviewTokenManager:
    """Get or create the preview token manager."""
    global _token_manager
    if _token_manager is None:
        _token_manager = PreviewTokenManager()
    return _token_manager


async def _ensure_connected() -> None:
    """Ensure the bridge client is connected."""
    client = _get_client()
    state = client.state

    if state == ConnectionState.RECONNECTING:
        raise ConnectionUnavailableError("Bridge is reconnecting, try again later")

    if state == ConnectionState.DISCONNECTED:
        raise NotConnectedError("Not connected to bridge")

    if state == ConnectionState.ERROR:
        raise ConnectionError(
            f"Connection in error state: {client._state_machine.last_error}"
        )

    if state == ConnectionState.CONNECTING:
        raise ConnectionUnavailableError("Connection in progress, try again later")

    if not client.connected:
        await client.connect()


@mcp.tool()
async def vphone_connect(
    timeout: float | None = Field(
        default=None,
        ge=1.0,
        le=60.0,
        description="Connection timeout in seconds",
    ),
) -> ConnectOutput:
    """
    Connect to the vphone bridge.

    Establishes a connection to the bridge daemon and performs handshake.
    Returns bridge capabilities and protocol version.

    The connection uses authentication via VPHONE_API_TOKEN environment variable
    if set. The token is sent as a Bearer token in the handshake.
    """
    client = _get_client()

    if client.connected:
        return ConnectOutput(
            status=client.state,
            features=client.features,
            version=str(client._version),
        )

    response = await client.connect()
    return ConnectOutput(
        status=client.state,
        features=client.features,
        version=str(response.version),
    )


@mcp.tool()
async def vphone_disconnect() -> StatusOutput:
    """
    Disconnect from the vphone bridge.

    Closes the UDS connection and transitions to DISCONNECTED state.
    All in-flight requests are cancelled with CONNECTION_LOST error.
    """
    client = _get_client()
    previous_state = client.state

    await client.disconnect()

    return StatusOutput(
        connected=False,
        state=client.state,
    )


@mcp.tool()
async def vphone_status() -> StatusOutput:
    """
    Get the current connection status.

    Returns the current state of the bridge connection without sending
    any messages to the bridge. This queries the internal state machine.

    States:
    - disconnected: No active connection
    - connecting: Connection in progress
    - connected: Active connection ready for requests
    - reconnecting: Connection lost, attempting recovery
    - error: Connection failed
    """
    client = _get_client()
    return StatusOutput(
        connected=client.connected,
        state=client.state,
    )


@mcp.tool()
async def vphone_ping() -> PingOutput:
    """
    Ping the bridge to check connectivity.

    Sends a ping message and measures round-trip latency.
    Requires an active connection.

    Raises:
        NotConnectedError: If not connected to bridge
        ConnectionUnavailableError: If bridge is reconnecting
    """
    await _ensure_connected()
    client = _get_client()

    start = time.monotonic()
    await client.request(MessageType.PING, {})
    latency_ms = (time.monotonic() - start) * 1000

    return PingOutput(latency_ms=latency_ms)


@mcp.tool()
async def vphone_version() -> VersionOutput:
    """
    Get the bridge version information.

    Returns protocol version and supported features.
    Requires an active connection.

    Raises:
        NotConnectedError: If not connected to bridge
        ConnectionUnavailableError: If bridge is reconnecting
    """
    await _ensure_connected()
    client = _get_client()
    response = await client.request(MessageType.VERSION, {})

    return VersionOutput(
        version=response.payload.get("version", "unknown"),
        protocol_version=response.payload.get("protocol_version", 1),
        features=response.payload.get("features", []),
    )


@mcp.tool()
async def vphone_hid_press(
    page: int = Field(..., ge=0, le=65535, description="HID usage page"),
    usage: int = Field(..., ge=0, le=65535, description="HID usage code"),
) -> HIDPressOutput:
    """
    Press and release a HID button.

    Sends a HID button press and release event. This is a complete
    press cycle (down then up) in a single operation.

    Args:
        page: HID usage page (e.g., 0x0C for Consumer page)
        usage: HID usage code within the page

    Returns:
        HIDPressOutput with success status
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": page, "usage": usage},
    )

    return HIDPressOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_hid_down(
    page: int = Field(..., ge=0, le=65535, description="HID usage page"),
    usage: int = Field(..., ge=0, le=65535, description="HID usage code"),
) -> HIDKeyOutput:
    """
    Press and hold a HID button.

    Sends a HID button down event. The button remains pressed until
    vphone_hid_up is called with the same page and usage.

    Args:
        page: HID usage page (e.g., 0x0C for Consumer page)
        usage: HID usage code within the page

    Returns:
        HIDKeyOutput with success status
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": page, "usage": usage, "down": True},
    )

    return HIDKeyOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_hid_up(
    page: int = Field(..., ge=0, le=65535, description="HID usage page"),
    usage: int = Field(..., ge=0, le=65535, description="HID usage code"),
) -> HIDKeyOutput:
    """
    Release a held HID button.

    Sends a HID button up event. Releases a button that was previously
    pressed with vphone_hid_down.

    Args:
        page: HID usage page (e.g., 0x0C for Consumer page)
        usage: HID usage code within the page

    Returns:
        HIDKeyOutput with success status
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": page, "usage": usage, "down": False},
    )

    return HIDKeyOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_home() -> HomeOutput:
    """
    Press the Home button.

    Simulates pressing the home button on the device.
    Equivalent to vphone_hid_press(HIDPage.CONSUMER, HIDUsage.HOME).
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": HIDPage.CONSUMER, "usage": HIDUsage.HOME},
    )
    return HomeOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_power() -> PowerOutput:
    """
    Press the Power button.

    Simulates pressing the power button on the device.
    Short press: sleep/wake. Long press: power dialog.
    Equivalent to vphone_hid_press(HIDPage.CONSUMER, HIDUsage.POWER).
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": HIDPage.CONSUMER, "usage": HIDUsage.POWER},
    )
    return PowerOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_volume_up() -> VolumeOutput:
    """
    Press the Volume Up button.

    Simulates pressing the volume up button on the device.
    Equivalent to vphone_hid_press(HIDPage.CONSUMER, HIDUsage.VOLUME_UP).
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": HIDPage.CONSUMER, "usage": HIDUsage.VOLUME_UP},
    )
    return VolumeOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_volume_down() -> VolumeOutput:
    """
    Press the Volume Down button.

    Simulates pressing the volume down button on the device.
    Equivalent to vphone_hid_press(HIDPage.CONSUMER, HIDUsage.VOLUME_DOWN).
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.HID,
        {"page": HIDPage.CONSUMER, "usage": HIDUsage.VOLUME_DOWN},
    )
    return VolumeOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_set_location(
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in degrees"),
    longitude: float = Field(
        ..., ge=-180.0, le=180.0, description="Longitude in degrees"
    ),
    altitude: float = Field(
        default=0.0, ge=-500.0, le=10000.0, description="Altitude in meters"
    ),
    horizontal_accuracy: float = Field(
        default=5.0, ge=0.0, le=10000.0, description="Horizontal accuracy in meters"
    ),
    vertical_accuracy: float = Field(
        default=5.0, ge=0.0, le=10000.0, description="Vertical accuracy in meters"
    ),
    speed: float = Field(
        default=0.0, ge=0.0, le=1000.0, description="Speed in meters per second"
    ),
    course: float = Field(
        default=0.0, ge=0.0, lt=360.0, description="Course in degrees (0-359.99)"
    ),
    timestamp: float | None = Field(
        default=None, ge=0.0, description="Unix timestamp, defaults to current time"
    ),
) -> SetLocationOutput:
    """
    Set the simulated GPS location of the device.

    Simulates a complete GPS location fix with all standard Core Location
    parameters. The device will report this location to all apps requesting
    location services.

    Args:
        latitude: Latitude in degrees (-90.0 to 90.0)
        longitude: Longitude in degrees (-180.0 to 180.0)
        altitude: Altitude in meters (default: 0.0)
        horizontal_accuracy: Horizontal accuracy in meters (default: 5.0)
        vertical_accuracy: Vertical accuracy in meters (default: 5.0)
        speed: Speed in meters per second (default: 0.0)
        course: Direction of travel in degrees, 0=north, 90=east (default: 0.0)
        timestamp: Unix timestamp for the location fix (default: current time)

    Returns:
        SetLocationOutput with success status and confirmed coordinates

    Raises:
        NotConnectedError: If not connected to bridge
        ConnectionUnavailableError: If bridge is reconnecting
    """
    await _ensure_connected()
    client = _get_client()

    current_timestamp = timestamp if timestamp is not None else time.time()

    response = await client.request(
        MessageType.LOCATION,
        {
            "lat": latitude,
            "lon": longitude,
            "alt": altitude,
            "hacc": horizontal_accuracy,
            "vacc": vertical_accuracy,
            "speed": speed,
            "course": course,
            "ts": current_timestamp,
        },
    )

    return SetLocationOutput(
        success=response.payload.get("success", False),
        latitude=latitude,
        longitude=longitude,
    )


@mcp.tool()
async def vphone_stop_location() -> StopLocationOutput:
    """
    Stop location simulation.

    Resets the device location to real GPS.
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(MessageType.LOCATION_STOP, {})
    return StopLocationOutput(success=response.payload.get("success", False))


@mcp.tool()
async def vphone_file_list(
    path: str = Field(..., description="Directory path to list"),
    recursive: bool = Field(default=False, description="List recursively"),
) -> FileListOutput:
    """
    List directory contents.

    Lists files and directories in the specified path. The path must be
    within an allowed directory (/var/mobile/Documents, /var/mobile/Media/DCIM,
    /var/mobile/Media/Pictures, or /var/tmp).

    Args:
        path: Absolute directory path to list.
        recursive: If True, list contents recursively.

    Returns:
        FileListOutput with list of FileInfo entries.

    Raises:
        PathSecurityError: If path validation fails.
        NotConnectedError: If not connected to bridge.
    """
    is_valid, error_msg = PathValidator.validate_path(path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.FILE_LIST,
        {"path": path, "recursive": recursive},
    )

    entries_data = response.payload.get("entries", [])
    entries = [
        FileInfo(
            name=entry.get("name", ""),
            path=entry.get("path", ""),
            type=FileType(entry.get("type", "file")),
            size=entry.get("size", 0),
            modified=entry.get("modified"),
        )
        for entry in entries_data
    ]

    return FileListOutput(entries=entries, path=path)


@mcp.tool()
async def vphone_file_download(
    path: str = Field(..., description="File path to download"),
    encoding: str = Field(
        default="base64", description="Content encoding: base64 or hex"
    ),
    include_content: bool = Field(default=True, description="Include file content"),
    max_size_mb: float = Field(default=3.0, description="Max file size in MB"),
    follow_symlinks: bool = Field(default=False, description="Follow symlinks"),
    offset: int = Field(default=0, description="Start offset for partial read"),
    length: int = Field(default=0, description="Length for partial read (0 = all)"),
) -> FileGetOutput:
    """
    Download file content or metadata.

    Downloads a file from the device. Can retrieve just metadata or the full
    content. Content is returned encoded as base64 or hex.

    Args:
        path: Absolute file path to download.
        encoding: Content encoding ("base64" or "hex").
        include_content: If True, include file content in response.
        max_size_mb: Maximum file size to download in megabytes.
        follow_symlinks: If True, follow symlinks (blocked by default).
        offset: Start offset for partial reads.
        length: Number of bytes to read (0 = entire file).

    Returns:
        FileGetOutput with metadata and optionally content.

    Raises:
        PathSecurityError: If path validation fails or symlink detected.
        FileNotFoundError: If file does not exist.
        NotConnectedError: If not connected to bridge.
    """
    is_valid, error_msg = PathValidator.validate_path(path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    await _ensure_connected()
    client = _get_client()

    file_encoding = FileEncoding.BASE64 if encoding == "base64" else FileEncoding.HEX

    response = await client.request(
        MessageType.FILE_GET,
        {
            "path": path,
            "encoding": file_encoding.value,
            "include_content": include_content,
            "max_size_mb": max_size_mb,
            "follow_symlinks": follow_symlinks,
            "offset": offset,
            "length": length,
        },
    )

    metadata_data = response.payload.get("metadata", {})
    metadata = FileMetadata(
        name=metadata_data.get("name", ""),
        path=metadata_data.get("path", ""),
        size=metadata_data.get("size", 0),
        is_dir=metadata_data.get("is_dir", False),
        mtime=metadata_data.get("mtime"),
        mime_type=metadata_data.get("mime_type"),
        truncated=metadata_data.get("truncated", False),
    )

    return FileGetOutput(
        metadata=metadata,
        data=response.payload.get("data"),
        encoding=file_encoding,
        size=response.payload.get("size", 0),
        size_warning=response.payload.get("size_warning"),
        chunk_info=response.payload.get("chunk_info"),
    )


@mcp.tool()
async def vphone_file_upload(
    path: str = Field(..., description="Destination path"),
    data: str = Field(..., description="File content (base64 or hex)"),
    encoding: str = Field(default="base64", description="Content encoding"),
    permissions: str = Field(default="644", description="Unix permissions (e.g., 644)"),
) -> FilePutOutput:
    """
    Upload file content (no overwrite).

    Uploads a file to the device. Fails if the file already exists.
    The path must be within an allowed directory.

    Args:
        path: Absolute destination file path.
        data: File content encoded as base64 or hex.
        encoding: Content encoding ("base64" or "hex").
        permissions: Unix file permissions (e.g., "644").

    Returns:
        FilePutOutput with path and size.

    Raises:
        PathSecurityError: If path validation fails.
        FileExistsError: If file already exists.
        NotConnectedError: If not connected to bridge.
    """
    is_valid, error_msg = PathValidator.validate_path(path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    await _ensure_connected()
    client = _get_client()

    file_encoding = FileEncoding.BASE64 if encoding == "base64" else FileEncoding.HEX

    response = await client.request(
        MessageType.FILE_PUT,
        {
            "path": path,
            "data": data,
            "encoding": file_encoding.value,
            "permissions": permissions,
            "overwrite": False,
        },
    )

    return FilePutOutput(
        path=response.payload.get("path", path),
        size=response.payload.get("size", 0),
        success=response.payload.get("success", True),
    )


@mcp.tool()
async def vphone_file_mkdir(
    path: str = Field(..., description="Directory path to create"),
    parents: bool = Field(default=False, description="Create parent directories"),
    exist_ok: bool = Field(default=False, description="Don't error if exists"),
) -> FileMkdirOutput:
    """
    Create a directory.

    Creates a directory at the specified path. Optionally creates parent
    directories and/or ignores existing directories.

    Args:
        path: Absolute directory path to create.
        parents: If True, create parent directories as needed.
        exist_ok: If True, don't error if directory exists.

    Returns:
        FileMkdirOutput with path and creation status.

    Raises:
        PathSecurityError: If path validation fails.
        NotConnectedError: If not connected to bridge.
    """
    is_valid, error_msg = PathValidator.validate_path(path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.FILE_MKDIR,
        {
            "path": path,
            "parents": parents,
            "exist_ok": exist_ok,
        },
    )

    return FileMkdirOutput(
        path=response.payload.get("path", path),
        created=response.payload.get("created", True),
        success=response.payload.get("success", True),
    )


@mcp.tool()
async def vphone_file_delete_preview(
    path: str = Field(..., description="Path to delete"),
) -> FileDeletePreviewOutput:
    """
    Preview file deletion.

    Generates a preview of what would be deleted. Returns a token that
    must be used to confirm the deletion within 5 minutes.

    Args:
        path: Absolute path to delete (file or directory).

    Returns:
        FileDeletePreviewOutput with preview token and would_delete list.

    Raises:
        PathSecurityError: If path validation fails.
        FileNotFoundError: If path does not exist.
        NotConnectedError: If not connected to bridge.
    """
    is_valid, error_msg = PathValidator.validate_path(path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.FILE_DELETE_PREVIEW,
        {"path": path},
    )

    token_manager = _get_token_manager()
    token, expires_at = token_manager.generate_token("delete", path)

    return FileDeletePreviewOutput(
        preview_token=token,
        path=path,
        would_delete=response.payload.get("would_delete", [path]),
        total_size=response.payload.get("total_size", 0),
        expires_at=expires_at,
    )


@mcp.tool()
async def vphone_file_delete_confirm(
    path: str = Field(..., description="Path to delete"),
    preview_token: str = Field(..., description="Token from preview step"),
    confirm: bool = Field(default=True, description="Confirm deletion"),
) -> FileDeleteConfirmOutput:
    """
    Execute file deletion.

    Executes the deletion after validating the preview token. The token
    must be valid, not expired, and match the path exactly.

    Args:
        path: Absolute path to delete.
        preview_token: Token returned by vphone_file_delete_preview.
        confirm: Must be True to execute deletion.

    Returns:
        FileDeleteConfirmOutput with deletion results.

    Raises:
        PathSecurityError: If path validation fails.
        VPhoneError: If preview token is invalid or expired.
        NotConnectedError: If not connected to bridge.
    """
    is_valid, error_msg = PathValidator.validate_path(path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    if not confirm:
        raise VPhoneError(
            "Deletion not confirmed", code=ErrorCode.CONFIRMATION_REQUIRED
        )

    token_manager = _get_token_manager()
    is_valid_token, token_error = token_manager.validate_token(
        preview_token, "delete", path
    )
    if not is_valid_token:
        raise VPhoneError(
            token_error or "Invalid preview token", code=ErrorCode.PREVIEW_TOKEN_INVALID
        )

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.FILE_DELETE_CONFIRM,
        {"path": path, "preview_token": preview_token},
    )

    token_manager.invalidate_token(preview_token)

    return FileDeleteConfirmOutput(
        path=path,
        deleted_count=response.payload.get("deleted_count", 0),
        freed_size=response.payload.get("freed_size", 0),
        success=response.payload.get("success", True),
    )


@mcp.tool()
async def vphone_file_rename_preview(
    old_path: str = Field(..., description="Source path"),
    new_path: str = Field(..., description="Destination path"),
) -> FileRenamePreviewOutput:
    """
    Preview file rename/move operation.

    Generates a preview of the rename operation. Returns a token that
    must be used to confirm the rename within 5 minutes.

    Args:
        old_path: Current path of file or directory.
        new_path: New path for file or directory.

    Returns:
        FileRenamePreviewOutput with preview token and overwrite status.

    Raises:
        PathSecurityError: If either path validation fails.
        FileNotFoundError: If old_path does not exist.
        NotConnectedError: If not connected to bridge.
    """
    is_valid_old, error_msg_old = PathValidator.validate_path(old_path)
    if not is_valid_old:
        raise PathSecurityError(error_msg_old, code=ErrorCode.FORBIDDEN_PATH)

    is_valid_new, error_msg_new = PathValidator.validate_path(new_path)
    if not is_valid_new:
        raise PathSecurityError(error_msg_new, code=ErrorCode.FORBIDDEN_PATH)

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.FILE_RENAME_PREVIEW,
        {"old_path": old_path, "new_path": new_path},
    )

    token_manager = _get_token_manager()
    token, expires_at = token_manager.generate_token("rename", f"{old_path}:{new_path}")

    return FileRenamePreviewOutput(
        preview_token=token,
        old_path=old_path,
        new_path=new_path,
        would_overwrite=response.payload.get("would_overwrite", False),
        expires_at=expires_at,
    )


@mcp.tool()
async def vphone_file_rename_confirm(
    old_path: str = Field(..., description="Source path"),
    new_path: str = Field(..., description="Destination path"),
    preview_token: str = Field(..., description="Token from preview step"),
    confirm: bool = Field(default=True, description="Confirm rename"),
) -> FileRenameConfirmOutput:
    """
    Execute file rename/move operation.

    Executes the rename after validating the preview token. The token
    must be valid, not expired, and match both paths exactly.

    Args:
        old_path: Current path of file or directory.
        new_path: New path for file or directory.
        preview_token: Token returned by vphone_file_rename_preview.
        confirm: Must be True to execute rename.

    Returns:
        FileRenameConfirmOutput with rename results.

    Raises:
        PathSecurityError: If either path validation fails.
        VPhoneError: If preview token is invalid or expired.
        NotConnectedError: If not connected to bridge.
    """
    is_valid_old, error_msg_old = PathValidator.validate_path(old_path)
    if not is_valid_old:
        raise PathSecurityError(error_msg_old, code=ErrorCode.FORBIDDEN_PATH)

    is_valid_new, error_msg_new = PathValidator.validate_path(new_path)
    if not is_valid_new:
        raise PathSecurityError(error_msg_new, code=ErrorCode.FORBIDDEN_PATH)

    if not confirm:
        raise VPhoneError("Rename not confirmed", code=ErrorCode.CONFIRMATION_REQUIRED)

    token_manager = _get_token_manager()
    is_valid_token, token_error = token_manager.validate_token(
        preview_token, "rename", f"{old_path}:{new_path}"
    )
    if not is_valid_token:
        raise VPhoneError(
            token_error or "Invalid preview token", code=ErrorCode.PREVIEW_TOKEN_INVALID
        )

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.FILE_RENAME_CONFIRM,
        {"old_path": old_path, "new_path": new_path, "preview_token": preview_token},
    )

    token_manager.invalidate_token(preview_token)

    return FileRenameConfirmOutput(
        old_path=old_path,
        new_path=new_path,
        success=response.payload.get("success", True),
    )


@mcp.tool()
async def vphone_devmode_status() -> DevModeStatusOutput:
    """
    Query the current developer mode status on the guest.

    Returns the current state of developer mode on the iOS guest.
    Developer mode is required for certain development operations.

    Returns:
        DevModeStatusOutput with enabled status

    Raises:
        NotConnectedError: If not connected to bridge
        ConnectionUnavailableError: If bridge is reconnecting
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.DEVMODE,
        {"action": DeveloperModeAction.STATUS.value},
    )

    return DevModeStatusOutput(
        enabled=response.payload.get("enabled", False),
    )


@mcp.tool()
async def vphone_devmode_enable() -> DevModeEnableOutput:
    """
    Arm developer mode on the guest device.

    Arms developer mode which will be activated after the next reboot.
    This does not immediately enable developer mode - the device must
    be restarted for the change to take effect.

    Returns:
        DevModeEnableOutput with success status and message

    Raises:
        NotConnectedError: If not connected to bridge
        ConnectionUnavailableError: If bridge is reconnecting
        VPhoneError: If developer mode arm fails
    """
    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.DEVMODE,
        {"action": DeveloperModeAction.ENABLE.value},
    )

    error_code = response.payload.get("error_code")
    if error_code == ErrorCode.XPC_NOT_AVAILABLE.value:
        raise VPhoneError(
            "Developer mode XPC service is not available on this guest",
            code=ErrorCode.XPC_NOT_AVAILABLE,
        )
    if error_code == ErrorCode.DEVMODE_ARM_FAILED.value:
        raise VPhoneError(
            response.payload.get("message", "Failed to arm developer mode"),
            code=ErrorCode.DEVMODE_ARM_FAILED,
        )

    return DevModeEnableOutput(
        already_enabled=response.payload.get("already_enabled", False),
        message=response.payload.get(
            "message", "Developer mode armed, reboot required"
        ),
    )


@mcp.tool()
async def vphone_ipa_install_preview(
    ipa_path: str = Field(..., description="Path to the IPA file on the guest"),
    registration: str = Field(
        default="User", description="Registration type - User or System"
    ),
) -> IPAInstallPreviewOutput:
    """
    Preview an IPA installation.

    Validates the IPA file and returns installation preview information.
    The preview token must be used to confirm the installation within 5 minutes.

    Args:
        ipa_path: Absolute path to the IPA file on the guest filesystem.
            Must be within an allowed directory.
        registration: Registration type for the app - "User" or "System".
            User registration installs for the current user.
            System registration installs for all users.

    Returns:
        IPAInstallPreviewOutput with preview token and app information

    Raises:
        PathSecurityError: If path validation fails
        FileNotFoundError: If IPA file does not exist
        VPhoneError: If registration type is invalid
        NotConnectedError: If not connected to bridge
    """
    is_valid, error_msg = PathValidator.validate_path(ipa_path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    registration_enum = IPARegistration.USER
    if registration.lower() == "system":
        registration_enum = IPARegistration.SYSTEM
    elif registration.lower() != "user":
        raise VPhoneError(
            f"Invalid registration type: {registration}. Must be 'User' or 'System'",
            code=ErrorCode.PROTOCOL_ERROR,
        )

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.IPA_INSTALL_PREVIEW,
        {
            "path": ipa_path,
            "registration": registration_enum.value,
        },
    )

    token_manager = _get_token_manager()
    token, expires_at = token_manager.generate_token("ipa_install", ipa_path)

    return IPAInstallPreviewOutput(
        preview_token=token,
        path=ipa_path,
        bundle_id=response.payload.get("bundle_id"),
        app_name=response.payload.get("app_name"),
        version=response.payload.get("version"),
        size_bytes=response.payload.get("size_bytes", 0),
        would_overwrite=response.payload.get("would_overwrite", False),
        expires_at=expires_at,
    )


@mcp.tool()
async def vphone_ipa_install_confirm(
    ipa_path: str = Field(..., description="Path to the IPA file on the guest"),
    preview_token: str = Field(..., description="Token from the preview step"),
) -> IPAInstallConfirmOutput:
    """
    Execute an IPA installation after preview confirmation.

    Installs the IPA file that was previously previewed. The preview token
    must be valid, not expired, and match the IPA path exactly.

    Args:
        ipa_path: Absolute path to the IPA file on the guest filesystem.
        preview_token: Token returned by vphone_ipa_install_preview.

    Returns:
        IPAInstallConfirmOutput with installation result and app details

    Raises:
        PathSecurityError: If path validation fails
        VPhoneError: If preview token is invalid or installation fails
        NotConnectedError: If not connected to bridge
    """
    is_valid, error_msg = PathValidator.validate_path(ipa_path)
    if not is_valid:
        raise PathSecurityError(error_msg, code=ErrorCode.FORBIDDEN_PATH)

    token_manager = _get_token_manager()
    is_valid_token, token_error = token_manager.validate_token(
        preview_token, "ipa_install", ipa_path
    )
    if not is_valid_token:
        raise VPhoneError(
            token_error or "Invalid preview token",
            code=ErrorCode.PREVIEW_TOKEN_INVALID,
        )

    await _ensure_connected()
    client = _get_client()

    response = await client.request(
        MessageType.IPA_INSTALL_CONFIRM,
        {
            "path": ipa_path,
            "preview_token": preview_token,
        },
    )

    token_manager.invalidate_token(preview_token)

    error_code = response.payload.get("error_code")
    if error_code == ErrorCode.XPC_NOT_AVAILABLE.value:
        raise VPhoneError(
            "Installation service is not available on this guest",
            code=ErrorCode.XPC_NOT_AVAILABLE,
        )
    if error_code == ErrorCode.IPA_INSTALL_FAILED.value:
        raise VPhoneError(
            response.payload.get("message", "IPA installation failed"),
            code=ErrorCode.IPA_INSTALL_FAILED,
        )

    return IPAInstallConfirmOutput(
        success=response.payload.get("success", True),
        bundle_id=response.payload.get("bundle_id"),
        install_path=response.payload.get("install_path"),
        message=response.payload.get("message"),
    )


def main():
    """Entry point for the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
