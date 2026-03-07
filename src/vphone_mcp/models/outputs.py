"""
VPhone MCP Output Models.

This module defines all Pydantic output models for MCP tool operations.
Each model represents the structured result returned from bridge operations.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from vphone_mcp.models.enums import (
    ConnectionState,
    Feature,
    FileEncoding,
    FileType,
)


class ConnectOutput(BaseModel):
    """Output from establishing connection to vphone bridge."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: ConnectionState
    features: list[Feature]
    version: str


class StatusOutput(BaseModel):
    """Output from querying current connection status."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    connected: bool
    state: ConnectionState
    uptime_seconds: float | None = None


class PingOutput(BaseModel):
    """Output from health check to guest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    latency_ms: float


class VersionOutput(BaseModel):
    """Output from querying guest daemon version."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    protocol_version: int
    features: list[Feature]


class HIDPressOutput(BaseModel):
    """Output from HID button press operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool


class HIDKeyOutput(BaseModel):
    """Output from HID key down or up event."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool


class HomeOutput(BaseModel):
    """Output from home button press convenience tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool


class PowerOutput(BaseModel):
    """Output from power button press convenience tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool


class VolumeOutput(BaseModel):
    """Output from volume button press convenience tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool


class SetLocationOutput(BaseModel):
    """Output from location simulation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool
    latitude: float
    longitude: float


class StopLocationOutput(BaseModel):
    """Output from stopping location simulation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool


class FileInfo(BaseModel):
    """A file or directory entry in listing."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    path: str
    type: FileType
    size: int
    modified: datetime | None = None


class FileListOutput(BaseModel):
    """Output from listing directory contents."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entries: list[FileInfo]
    path: str


class FileMetadata(BaseModel):
    """File metadata without content."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    path: str
    size: int
    is_dir: bool
    mtime: datetime | None
    mime_type: str | None = None
    truncated: bool = False


class FileGetOutput(BaseModel):
    """Output from downloading a file."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    metadata: FileMetadata
    data: str | None = None
    encoding: FileEncoding = FileEncoding.BASE64
    size: int
    size_warning: str | None = None
    chunk_info: dict | None = None


class FileMkdirOutput(BaseModel):
    """Output from directory creation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    created: bool
    success: bool = True


class FilePutOutput(BaseModel):
    """Output from file upload."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    size: int
    success: bool = True


class FilePutPreviewOutput(BaseModel):
    """Output from upload preview."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preview_token: str
    path: str
    size: int
    would_overwrite: bool = False
    available_space: int | None = None
    expires_at: datetime


class FilePutConfirmOutput(BaseModel):
    """Output from confirmed file upload."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool
    path: str


class FileDeletePreviewOutput(BaseModel):
    """Output from deletion preview."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preview_token: str
    path: str
    would_delete: list[str]
    total_size: int
    expires_at: datetime


class FileDeleteConfirmOutput(BaseModel):
    """Output from confirmed file deletion."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    deleted_count: int
    freed_size: int
    success: bool = True


class FileRenamePreviewOutput(BaseModel):
    """Output from rename preview."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preview_token: str
    old_path: str
    new_path: str
    would_overwrite: bool = False
    expires_at: datetime


class FileRenameConfirmOutput(BaseModel):
    """Output from confirmed rename operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    old_path: str
    new_path: str
    success: bool = True


class FileUploadPreviewOutput(BaseModel):
    """Output from upload preview operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preview_token: str
    path: str
    would_overwrite: bool = False
    available_space: int = 0
    expires_at: datetime


class FileUploadConfirmOutput(BaseModel):
    """Output from confirmed upload operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool
    path: str
    size: int


class DevModeStatusOutput(BaseModel):
    """Output from developer mode status query."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool


class DevModeEnableOutput(BaseModel):
    """Output from developer mode enable action."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    already_enabled: bool
    message: str


class IPAInstallPreviewOutput(BaseModel):
    """Output from IPA installation preview."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preview_token: str
    path: str
    bundle_id: str | None = None
    app_name: str | None = None
    version: str | None = None
    size_bytes: int = 0
    would_overwrite: bool = False
    expires_at: datetime


class IPAInstallConfirmOutput(BaseModel):
    """Output from confirmed IPA installation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    success: bool
    bundle_id: str | None = None
    install_path: str | None = None
    message: str | None = None


class ScreenshotMetadataOutput(BaseModel):
    """Output from screenshot metadata query."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    width: int
    height: int
    format: str
    size: int
    created: datetime | None = None


class ErrorInfo(BaseModel):
    """Structured error information."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    message: str
    details: dict[str, Any] | None = None


class ConnectionInfo(BaseModel):
    """Information about the current connection."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: ConnectionState
    guest_name: str | None = None
    capabilities: list[str] = []
