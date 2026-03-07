"""
VPhone MCP Input Models.

This module defines all Pydantic input models for MCP tool operations.
Each model validates input parameters before transmission to the bridge.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from vphone_mcp.models.enums import (
    DeveloperModeAction,
    FileEncoding,
    IPARegistration,
)


class ConnectInput(BaseModel):
    """Input for establishing connection to vphone bridge."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    timeout: float | None = Field(default=None, ge=1.0, le=60.0)


class StatusInput(BaseModel):
    """Input for querying current connection status."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class PingInput(BaseModel):
    """Input for sending health check to guest."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class VersionInput(BaseModel):
    """Input for querying guest daemon version."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class HIDPressInput(BaseModel):
    """Input for HID button press and release operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page: int = Field(..., ge=0, le=65535)
    usage: int = Field(..., ge=0, le=65535)
    duration_ms: int = Field(default=100, ge=10, le=5000)


class HIDKeyInput(BaseModel):
    """Input for HID key down or up event."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page: int = Field(..., ge=0, le=65535)
    usage: int = Field(..., ge=0, le=65535)
    down: bool


class HomeInput(BaseModel):
    """Input for home button press convenience tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class PowerInput(BaseModel):
    """Input for power button press convenience tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    duration_ms: int = Field(default=100, ge=100, le=10000)


class VolumeInput(BaseModel):
    """Input for volume button press convenience tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    direction: Literal["up", "down"]


class SetLocationInput(BaseModel):
    """Input for location simulation with boundary validation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    altitude: float = Field(default=0.0, ge=-500.0, le=10000.0)
    horizontal_accuracy: float = Field(default=5.0, ge=0.0, le=10000.0)
    vertical_accuracy: float = Field(default=10.0, ge=0.0, le=10000.0)
    speed: float = Field(default=0.0, ge=0.0, le=1000.0)
    course: float = Field(default=0.0, ge=0.0, lt=360.0)


class StopLocationInput(BaseModel):
    """Input for stopping location simulation."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class FileListInput(BaseModel):
    """Input for listing directory contents."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    recursive: bool = Field(default=False)


class FileGetInput(BaseModel):
    """Input for downloading a file from guest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    encoding: FileEncoding = Field(default=FileEncoding.BASE64)
    include_content: bool = Field(default=True)
    max_size_mb: float = Field(default=3.0, ge=0.1, le=3.0)
    follow_symlinks: bool = Field(default=False)
    offset: int = Field(default=0, ge=0)
    length: int = Field(default=0, ge=0)


class FileMkdirInput(BaseModel):
    """Input for creating a directory."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    parents: bool = Field(default=False)
    exist_ok: bool = Field(default=False)


class FilePutInput(BaseModel):
    """Input for uploading a file without overwrite."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    data: str
    encoding: FileEncoding = Field(default=FileEncoding.BASE64)
    permissions: str = Field(default="644", pattern=r"^[0-7]{3}$")


class FilePutPreviewInput(BaseModel):
    """Input for previewing a file upload with overwrite."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    data: str
    encoding: FileEncoding = Field(default=FileEncoding.BASE64)
    size: int = Field(..., ge=0)


class FilePutConfirmInput(BaseModel):
    """Input for executing file upload with overwrite."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    data: str
    encoding: FileEncoding = Field(default=FileEncoding.BASE64)
    permissions: str = Field(default="644", pattern=r"^[0-7]{3}$")
    preview_token: str = Field(..., min_length=1)
    signature: str | None = Field(default=None)
    confirm: bool = Field(default=True)


class FileDeletePreviewInput(BaseModel):
    """Input for previewing a deletion operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)


class FileDeleteConfirmInput(BaseModel):
    """Input for executing file or directory deletion."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    preview_token: str = Field(..., min_length=1)
    signature: str | None = Field(default=None)
    confirm: bool = Field(default=True)


class FileRenamePreviewInput(BaseModel):
    """Input for previewing a rename or move operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    old_path: str = Field(..., min_length=1, max_length=4096)
    new_path: str = Field(..., min_length=1, max_length=4096)


class FileRenameConfirmInput(BaseModel):
    """Input for executing rename or move operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    old_path: str = Field(..., min_length=1, max_length=4096)
    new_path: str = Field(..., min_length=1, max_length=4096)
    preview_token: str = Field(..., min_length=1)
    signature: str | None = Field(default=None)
    confirm: bool = Field(default=True)


class FileUploadPreviewInput(BaseModel):
    """Input for previewing a file upload operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    size: int = Field(..., ge=0)


class FileUploadConfirmInput(BaseModel):
    """Input for executing file upload after preview."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    data: str
    encoding: FileEncoding = Field(default=FileEncoding.BASE64)
    preview_token: str = Field(..., min_length=1)
    signature: str | None = Field(default=None)
    confirm: bool = Field(default=True)


class DevModeInput(BaseModel):
    """Input for developer mode operations."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: DeveloperModeAction


class IPAInstallPreviewInput(BaseModel):
    """Input for previewing IPA installation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    registration: IPARegistration = Field(default=IPARegistration.USER)
    cert_path: str | None = Field(default=None)


class IPAInstallConfirmInput(BaseModel):
    """Input for executing IPA installation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    preview_token: str = Field(..., min_length=1)
    signature: str | None = Field(default=None)
    registration: IPARegistration = Field(default=IPARegistration.USER)
    cert_path: str | None = Field(default=None)
    confirm: bool = Field(default=True)


class ScreenshotMetadataInput(BaseModel):
    """Input for retrieving screenshot metadata."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(..., min_length=1, max_length=4096)
    follow_symlinks: bool = Field(default=False)
