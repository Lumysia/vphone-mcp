"""
Tests for File System MCP tools.

Tests path validation integration, two-step deletion flow, and file operations.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from vphone_mcp.server import (
    vphone_file_list,
    vphone_file_download,
    vphone_file_upload,
    vphone_file_mkdir,
    vphone_file_delete_preview,
    vphone_file_delete_confirm,
    vphone_file_rename_preview,
    vphone_file_rename_confirm,
    _get_token_manager,
)
from vphone_mcp.models.enums import FileType, FileEncoding, ErrorCode
from vphone_mcp.models.outputs import (
    FileListOutput,
    FileGetOutput,
    FilePutOutput,
    FileMkdirOutput,
    FileDeletePreviewOutput,
    FileDeleteConfirmOutput,
    FileRenamePreviewOutput,
    FileRenameConfirmOutput,
)
from vphone_mcp.errors.exceptions import (
    PathSecurityError,
    VPhoneError,
)


@pytest.fixture
def mock_client():
    """Create a mock bridge client."""
    client = MagicMock()
    client.connected = True
    client.state = MagicMock()
    client.state.value = "connected"
    client.request = AsyncMock()
    return client


@pytest.fixture
def token_manager():
    """Get the token manager instance."""
    return _get_token_manager()


class TestPathValidationIntegration:
    """Tests for path validation integration in file tools."""

    @pytest.mark.asyncio
    async def test_file_list_valid_path(self, mock_client):
        """Test file_list with a valid path."""
        mock_client.request.return_value = MagicMock(
            payload={
                "entries": [
                    {
                        "name": "test.txt",
                        "path": "/var/mobile/Documents/test.txt",
                        "type": "file",
                        "size": 100,
                    },
                    {
                        "name": "folder",
                        "path": "/var/mobile/Documents/folder",
                        "type": "directory",
                        "size": 0,
                    },
                ]
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_list(path="/var/mobile/Documents")

        assert isinstance(result, FileListOutput)
        assert result.path == "/var/mobile/Documents"
        assert len(result.entries) == 2

    @pytest.mark.asyncio
    async def test_file_list_blocked_path(self, mock_client):
        """Test file_list with a blocked path returns FORBIDDEN_PATH."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(PathSecurityError) as exc_info:
                    await vphone_file_list(path="/System")

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_file_list_path_traversal(self, mock_client):
        """Test file_list with path traversal returns FORBIDDEN_PATH."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(PathSecurityError) as exc_info:
                    await vphone_file_list(path="/var/mobile/Documents/../../../etc")

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_file_download_valid_path(self, mock_client):
        """Test file_download with a valid path."""
        mock_client.request.return_value = MagicMock(
            payload={
                "metadata": {
                    "name": "test.txt",
                    "path": "/var/mobile/Documents/test.txt",
                    "size": 100,
                    "is_dir": False,
                },
                "data": "dGVzdCBjb250ZW50",
                "size": 100,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_download(
                    path="/var/mobile/Documents/test.txt"
                )

        assert isinstance(result, FileGetOutput)
        assert result.metadata.name == "test.txt"

    @pytest.mark.asyncio
    async def test_file_download_blocked_path(self, mock_client):
        """Test file_download with a blocked path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(PathSecurityError) as exc_info:
                    await vphone_file_download(path="/private/var/db")

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_file_upload_valid_path(self, mock_client):
        """Test file_upload with a valid path."""
        mock_client.request.return_value = MagicMock(
            payload={
                "path": "/var/mobile/Documents/uploaded.txt",
                "size": 12,
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_upload(
                    path="/var/mobile/Documents/uploaded.txt",
                    data="dGVzdCBjb250ZW50",
                )

        assert isinstance(result, FilePutOutput)
        assert result.success is True

    @pytest.mark.asyncio
    async def test_file_upload_blocked_path(self, mock_client):
        """Test file_upload with a blocked path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(PathSecurityError) as exc_info:
                    await vphone_file_upload(
                        path="/usr/local/test.txt",
                        data="dGVzdA==",
                    )

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_file_mkdir_valid_path(self, mock_client):
        """Test file_mkdir with a valid path."""
        mock_client.request.return_value = MagicMock(
            payload={
                "path": "/var/mobile/Documents/newdir",
                "created": True,
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_mkdir(
                    path="/var/mobile/Documents/newdir",
                    parents=True,
                )

        assert isinstance(result, FileMkdirOutput)
        assert result.created is True

    @pytest.mark.asyncio
    async def test_file_mkdir_blocked_path(self, mock_client):
        """Test file_mkdir with a blocked path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(PathSecurityError) as exc_info:
                    await vphone_file_mkdir(path="/bin/newdir")

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH


class TestTwoStepDeletionFlow:
    """Tests for two-step deletion flow with preview tokens."""

    @pytest.mark.asyncio
    async def test_delete_preview_returns_token(self, mock_client, token_manager):
        """Test delete_preview returns a valid token and would_delete list."""
        mock_client.request.return_value = MagicMock(
            payload={
                "would_delete": ["/var/mobile/Documents/test.txt"],
                "total_size": 100,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_file_delete_preview(
                        path="/var/mobile/Documents/test.txt"
                    )

        assert isinstance(result, FileDeletePreviewOutput)
        assert result.preview_token.startswith("pv_")
        assert "/var/mobile/Documents/test.txt" in result.would_delete
        assert result.total_size == 100

    @pytest.mark.asyncio
    async def test_delete_confirm_with_valid_token(self, mock_client, token_manager):
        """Test delete_confirm succeeds with a valid token."""
        preview_result = token_manager.generate_token(
            "delete", "/var/mobile/Documents/test.txt"
        )
        token = preview_result[0]

        mock_client.request.return_value = MagicMock(
            payload={
                "deleted_count": 1,
                "freed_size": 100,
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_file_delete_confirm(
                        path="/var/mobile/Documents/test.txt",
                        preview_token=token,
                        confirm=True,
                    )

        assert isinstance(result, FileDeleteConfirmOutput)
        assert result.success is True
        assert result.deleted_count == 1

    @pytest.mark.asyncio
    async def test_delete_confirm_with_invalid_token(self, mock_client, token_manager):
        """Test delete_confirm fails with an invalid token."""
        mock_client.request.return_value = MagicMock(
            payload={
                "deleted_count": 0,
                "freed_size": 0,
                "success": False,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_file_delete_confirm(
                            path="/var/mobile/Documents/test.txt",
                            preview_token="invalid_token",
                            confirm=True,
                        )

        assert exc_info.value.code == ErrorCode.PREVIEW_TOKEN_INVALID

    @pytest.mark.asyncio
    async def test_delete_confirm_with_wrong_path(self, mock_client, token_manager):
        """Test delete_confirm fails when token path doesn't match."""
        token, _ = token_manager.generate_token(
            "delete", "/var/mobile/Documents/other.txt"
        )

        mock_client.request.return_value = MagicMock(
            payload={
                "deleted_count": 0,
                "freed_size": 0,
                "success": False,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_file_delete_confirm(
                            path="/var/mobile/Documents/test.txt",
                            preview_token=token,
                            confirm=True,
                        )

        assert exc_info.value.code == ErrorCode.PREVIEW_TOKEN_INVALID

    @pytest.mark.asyncio
    async def test_delete_confirm_without_confirm(self, mock_client, token_manager):
        """Test delete_confirm fails when confirm=False."""
        token, _ = token_manager.generate_token(
            "delete", "/var/mobile/Documents/test.txt"
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_file_delete_confirm(
                            path="/var/mobile/Documents/test.txt",
                            preview_token=token,
                            confirm=False,
                        )

        assert exc_info.value.code == ErrorCode.CONFIRMATION_REQUIRED


class TestTwoStepRenameFlow:
    """Tests for two-step rename flow with preview tokens."""

    @pytest.mark.asyncio
    async def test_rename_preview_returns_token(self, mock_client, token_manager):
        """Test rename_preview returns a valid token."""
        mock_client.request.return_value = MagicMock(
            payload={
                "would_overwrite": False,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_file_rename_preview(
                        old_path="/var/mobile/Documents/old.txt",
                        new_path="/var/mobile/Documents/new.txt",
                    )

        assert isinstance(result, FileRenamePreviewOutput)
        assert result.preview_token.startswith("pv_")
        assert result.old_path == "/var/mobile/Documents/old.txt"
        assert result.new_path == "/var/mobile/Documents/new.txt"

    @pytest.mark.asyncio
    async def test_rename_confirm_with_valid_token(self, mock_client, token_manager):
        """Test rename_confirm succeeds with a valid token."""
        token, _ = token_manager.generate_token(
            "rename", "/var/mobile/Documents/old.txt:/var/mobile/Documents/new.txt"
        )

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_file_rename_confirm(
                        old_path="/var/mobile/Documents/old.txt",
                        new_path="/var/mobile/Documents/new.txt",
                        preview_token=token,
                        confirm=True,
                    )

        assert isinstance(result, FileRenameConfirmOutput)
        assert result.success is True

    @pytest.mark.asyncio
    async def test_rename_confirm_with_invalid_token(self, mock_client, token_manager):
        """Test rename_confirm fails with an invalid token."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": False,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_file_rename_confirm(
                            old_path="/var/mobile/Documents/old.txt",
                            new_path="/var/mobile/Documents/new.txt",
                            preview_token="invalid_token",
                            confirm=True,
                        )

        assert exc_info.value.code == ErrorCode.PREVIEW_TOKEN_INVALID

    @pytest.mark.asyncio
    async def test_rename_preview_blocked_old_path(self, mock_client, token_manager):
        """Test rename_preview fails with blocked old_path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(PathSecurityError) as exc_info:
                        await vphone_file_rename_preview(
                            old_path="/System/test.txt",
                            new_path="/var/mobile/Documents/test.txt",
                        )

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_rename_preview_blocked_new_path(self, mock_client, token_manager):
        """Test rename_preview fails with blocked new_path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(PathSecurityError) as exc_info:
                        await vphone_file_rename_preview(
                            old_path="/var/mobile/Documents/test.txt",
                            new_path="/System/test.txt",
                        )

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH


class TestFileOperations:
    """Tests for basic file operations."""

    @pytest.mark.asyncio
    async def test_file_list_returns_entries(self, mock_client):
        """Test file_list returns directory entries."""
        mock_client.request.return_value = MagicMock(
            payload={
                "entries": [
                    {
                        "name": "file1.txt",
                        "path": "/var/mobile/Documents/file1.txt",
                        "type": "file",
                        "size": 100,
                        "modified": "2024-01-01T00:00:00Z",
                    },
                    {
                        "name": "subdir",
                        "path": "/var/mobile/Documents/subdir",
                        "type": "directory",
                        "size": 0,
                    },
                ]
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_list(
                    path="/var/mobile/Documents",
                    recursive=True,
                )

        assert isinstance(result, FileListOutput)
        assert len(result.entries) == 2
        assert result.entries[0].name == "file1.txt"
        assert result.entries[0].type == FileType.FILE
        assert result.entries[1].name == "subdir"
        assert result.entries[1].type == FileType.DIRECTORY

    @pytest.mark.asyncio
    async def test_file_download_returns_metadata_and_content(self, mock_client):
        """Test file_download returns metadata and content."""
        mock_client.request.return_value = MagicMock(
            payload={
                "metadata": {
                    "name": "test.txt",
                    "path": "/var/mobile/Documents/test.txt",
                    "size": 12,
                    "is_dir": False,
                    "mtime": "2024-01-01T00:00:00Z",
                    "mime_type": "text/plain",
                },
                "data": "dGVzdCBjb250ZW50",
                "size": 12,
                "encoding": "base64",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_download(
                    path="/var/mobile/Documents/test.txt",
                    encoding="base64",
                    include_content=True,
                )

        assert isinstance(result, FileGetOutput)
        assert result.metadata.name == "test.txt"
        assert result.metadata.size == 12
        assert result.data == "dGVzdCBjb250ZW50"
        assert result.encoding == FileEncoding.BASE64

    @pytest.mark.asyncio
    async def test_file_upload_creates_file(self, mock_client):
        """Test file_upload creates a file."""
        mock_client.request.return_value = MagicMock(
            payload={
                "path": "/var/mobile/Documents/new.txt",
                "size": 8,
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_upload(
                    path="/var/mobile/Documents/new.txt",
                    data="dGVzdA==",
                    encoding="base64",
                    permissions="644",
                )

        assert isinstance(result, FilePutOutput)
        assert result.success is True
        assert result.size == 8

    @pytest.mark.asyncio
    async def test_file_mkdir_creates_directory(self, mock_client):
        """Test file_mkdir creates a directory."""
        mock_client.request.return_value = MagicMock(
            payload={
                "path": "/var/mobile/Documents/newdir",
                "created": True,
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_file_mkdir(
                    path="/var/mobile/Documents/newdir",
                    parents=True,
                    exist_ok=True,
                )

        assert isinstance(result, FileMkdirOutput)
        assert result.created is True
        assert result.success is True


class TestErrorHandling:
    """Tests for error handling scenarios."""

    @pytest.mark.asyncio
    async def test_file_not_found_error(self, mock_client):
        """Test file operations raise FileNotFoundError for missing files."""
        from vphone_mcp.errors.exceptions import FileNotFoundError

        mock_client.request.side_effect = FileNotFoundError(
            "File not found", code=ErrorCode.FILE_NOT_FOUND
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(FileNotFoundError) as exc_info:
                    await vphone_file_download(
                        path="/var/mobile/Documents/nonexistent.txt"
                    )

        assert exc_info.value.code == ErrorCode.FILE_NOT_FOUND

    @pytest.mark.asyncio
    async def test_symlink_handling(self, mock_client):
        """Test symlink detection raises SymlinkError."""
        from vphone_mcp.errors.exceptions import SymlinkError

        mock_client.request.side_effect = SymlinkError(
            "Symlink detected", code=ErrorCode.SYMLINK_DETECTED
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(SymlinkError) as exc_info:
                    await vphone_file_download(
                        path="/var/mobile/Documents/symlink",
                        follow_symlinks=False,
                    )

        assert exc_info.value.code == ErrorCode.SYMLINK_DETECTED

    @pytest.mark.asyncio
    async def test_permission_denied_error(self, mock_client):
        """Test permission denied raises PathSecurityError."""
        mock_client.request.side_effect = PathSecurityError(
            "Permission denied", code=ErrorCode.FORBIDDEN_PATH
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(PathSecurityError) as exc_info:
                    await vphone_file_list(path="/var/mobile/Documents/protected")

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH


class TestTokenSingleUse:
    """Tests for token single-use enforcement."""

    @pytest.mark.asyncio
    async def test_token_is_single_use(self, mock_client, token_manager):
        """Test that a token can only be used once."""
        token, _ = token_manager.generate_token(
            "delete", "/var/mobile/Documents/test.txt"
        )

        mock_client.request.return_value = MagicMock(
            payload={
                "deleted_count": 1,
                "freed_size": 100,
                "success": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result1 = await vphone_file_delete_confirm(
                        path="/var/mobile/Documents/test.txt",
                        preview_token=token,
                        confirm=True,
                    )

        assert result1.success is True

        is_valid, error_msg = token_manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )
        assert is_valid is False
        assert "already been used" in error_msg

    @pytest.mark.asyncio
    async def test_token_expiry(self, mock_client):
        """Test that expired tokens are rejected."""
        from vphone_mcp.security.token_manager import PreviewTokenManager
        import secrets
        import hmac
        import hashlib
        from datetime import timedelta

        token_manager = PreviewTokenManager()

        old_timestamp = int(
            (datetime.now(timezone.utc) - timedelta(seconds=400)).timestamp()
        )
        random_hex = secrets.token_hex(16)
        message = f"{old_timestamp}:{random_hex}:delete:/var/mobile/Documents/test.txt"
        signature = hmac.new(
            token_manager._secret.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        expired_token = f"pv_{old_timestamp}_{random_hex}_{signature}"

        is_valid, error_msg = token_manager.validate_token(
            expired_token, "delete", "/var/mobile/Documents/test.txt"
        )
        assert is_valid is False
        assert "expired" in error_msg.lower()
