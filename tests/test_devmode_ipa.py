"""
Tests for Developer Mode and IPA Installation MCP tools.

Tests developer mode status/enable and IPA installation preview/confirm flows.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from vphone_mcp.server import (
    vphone_devmode_status,
    vphone_devmode_enable,
    vphone_ipa_install_preview,
    vphone_ipa_install_confirm,
    _get_token_manager,
)
from vphone_mcp.models.enums import (
    MessageType,
    ErrorCode,
    IPARegistration,
    DeveloperModeAction,
)
from vphone_mcp.models.outputs import (
    DevModeStatusOutput,
    DevModeEnableOutput,
    IPAInstallPreviewOutput,
    IPAInstallConfirmOutput,
)
from vphone_mcp.errors.exceptions import (
    PathSecurityError,
    VPhoneError,
    NotConnectedError,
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


class TestDevModeStatus:
    """Tests for developer mode status query."""

    @pytest.mark.asyncio
    async def test_devmode_status_enabled(self, mock_client):
        """Test status returns enabled=True when developer mode is active."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "enabled": True,
                "status_details": "Developer mode is active",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_devmode_status()

        assert isinstance(result, DevModeStatusOutput)
        assert result.enabled is True
        mock_client.request.assert_called_once_with(
            MessageType.DEVMODE,
            {"action": DeveloperModeAction.STATUS.value},
        )

    @pytest.mark.asyncio
    async def test_devmode_status_disabled(self, mock_client):
        """Test status returns enabled=False when developer mode is inactive."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "enabled": False,
                "status_details": "Developer mode is not enabled",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_devmode_status()

        assert isinstance(result, DevModeStatusOutput)
        assert result.enabled is False

    @pytest.mark.asyncio
    async def test_devmode_status_not_connected(self, mock_client):
        """Test status raises error when not connected."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch(
                "vphone_mcp.server._ensure_connected",
                side_effect=NotConnectedError("Not connected to bridge"),
            ):
                with pytest.raises(NotConnectedError):
                    await vphone_devmode_status()

    @pytest.mark.asyncio
    async def test_devmode_status_xpc_not_available(self, mock_client):
        """Test status handles XPC_NOT_AVAILABLE error from guest."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": False,
                "error": {
                    "code": "xpc_not_available",
                    "message": "AMFI XPC service not available",
                },
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_devmode_status()

        assert isinstance(result, DevModeStatusOutput)
        assert result.enabled is False


class TestDevModeEnable:
    """Tests for developer mode enable action."""

    @pytest.mark.asyncio
    async def test_devmode_enable_success(self, mock_client):
        """Test enable returns success when developer mode is armed."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "already_enabled": False,
                "message": "Developer mode armed. Reboot required.",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_devmode_enable()

        assert isinstance(result, DevModeEnableOutput)
        assert result.already_enabled is False
        assert "reboot" in result.message.lower()
        mock_client.request.assert_called_once_with(
            MessageType.DEVMODE,
            {"action": DeveloperModeAction.ENABLE.value},
        )

    @pytest.mark.asyncio
    async def test_devmode_enable_already_enabled(self, mock_client):
        """Test enable returns already_enabled=True when already active."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "already_enabled": True,
                "message": "Developer mode is already enabled",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                result = await vphone_devmode_enable()

        assert isinstance(result, DevModeEnableOutput)
        assert result.already_enabled is True

    @pytest.mark.asyncio
    async def test_devmode_enable_not_connected(self, mock_client):
        """Test enable raises error when not connected."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch(
                "vphone_mcp.server._ensure_connected",
                side_effect=NotConnectedError("Not connected to bridge"),
            ):
                with pytest.raises(NotConnectedError):
                    await vphone_devmode_enable()

    @pytest.mark.asyncio
    async def test_devmode_enable_xpc_not_available(self, mock_client):
        """Test enable handles XPC_NOT_AVAILABLE error."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": False,
                "error_code": ErrorCode.XPC_NOT_AVAILABLE.value,
                "message": "AMFI XPC service not available",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(VPhoneError) as exc_info:
                    await vphone_devmode_enable()

        assert exc_info.value.code == ErrorCode.XPC_NOT_AVAILABLE

    @pytest.mark.asyncio
    async def test_devmode_enable_arm_failed(self, mock_client):
        """Test enable handles DEVMODE_ARM_FAILED error."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": False,
                "error_code": ErrorCode.DEVMODE_ARM_FAILED.value,
                "message": "Failed to arm developer mode: AMFI error",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with pytest.raises(VPhoneError) as exc_info:
                    await vphone_devmode_enable()

        assert exc_info.value.code == ErrorCode.DEVMODE_ARM_FAILED


class TestIPAInstallPreview:
    """Tests for IPA installation preview."""

    @pytest.mark.asyncio
    async def test_ipa_install_preview_success(self, mock_client, token_manager):
        """Test preview returns token and metadata for valid IPA."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "1.0.0",
                "size_bytes": 10485760,
                "would_overwrite": False,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_ipa_install_preview(
                        ipa_path="/var/mobile/Documents/app.ipa",
                        registration="User",
                    )

        assert isinstance(result, IPAInstallPreviewOutput)
        assert result.preview_token.startswith("pv_")
        assert result.path == "/var/mobile/Documents/app.ipa"
        assert result.bundle_id == "com.example.app"
        assert result.app_name == "Example App"
        assert result.version == "1.0.0"
        assert result.size_bytes == 10485760
        assert result.would_overwrite is False
        assert result.expires_at > datetime.now(timezone.utc)

    @pytest.mark.asyncio
    async def test_ipa_install_preview_user_registration(
        self, mock_client, token_manager
    ):
        """Test preview uses User registration by default."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "1.0.0",
                "size_bytes": 10485760,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_ipa_install_preview(
                        ipa_path="/var/mobile/Documents/app.ipa",
                        registration="User",
                    )

        call_args = mock_client.request.call_args
        assert call_args[0][0] == MessageType.IPA_INSTALL_PREVIEW
        assert call_args[0][1]["registration"] == IPARegistration.USER.value

    @pytest.mark.asyncio
    async def test_ipa_install_preview_system_registration(
        self, mock_client, token_manager
    ):
        """Test preview uses System registration when specified."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "1.0.0",
                "size_bytes": 10485760,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_ipa_install_preview(
                        ipa_path="/var/mobile/Documents/app.ipa",
                        registration="System",
                    )

        call_args = mock_client.request.call_args
        assert call_args[0][1]["registration"] == IPARegistration.SYSTEM.value

    @pytest.mark.asyncio
    async def test_ipa_install_preview_invalid_path(self, mock_client, token_manager):
        """Test preview raises PathSecurityError for blocked path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(PathSecurityError) as exc_info:
                        await vphone_ipa_install_preview(
                            ipa_path="/System/app.ipa",
                            registration="User",
                        )

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_ipa_install_preview_invalid_registration(
        self, mock_client, token_manager
    ):
        """Test preview handles invalid registration type."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_ipa_install_preview(
                            ipa_path="/var/mobile/Documents/app.ipa",
                            registration="Invalid",
                        )

        assert exc_info.value.code == ErrorCode.PROTOCOL_ERROR

    @pytest.mark.asyncio
    async def test_ipa_install_preview_not_connected(self, mock_client, token_manager):
        """Test preview raises error when not connected."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch(
                "vphone_mcp.server._ensure_connected",
                side_effect=NotConnectedError("Not connected to bridge"),
            ):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(NotConnectedError):
                        await vphone_ipa_install_preview(
                            ipa_path="/var/mobile/Documents/app.ipa",
                            registration="User",
                        )

    @pytest.mark.asyncio
    async def test_ipa_install_preview_token_generated(
        self, mock_client, token_manager
    ):
        """Test preview token is HMAC-signed with correct format."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "1.0.0",
                "size_bytes": 10485760,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_ipa_install_preview(
                        ipa_path="/var/mobile/Documents/app.ipa",
                        registration="User",
                    )

        token = result.preview_token
        assert token.startswith("pv_")
        parts = token.split("_")
        assert len(parts) == 4
        assert parts[0] == "pv"
        assert parts[1].isdigit()
        assert len(parts[2]) == 32
        assert len(parts[3]) == 64


class TestIPAInstallConfirm:
    """Tests for IPA installation confirmation."""

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_success(self, mock_client, token_manager):
        """Test installation succeeds with valid token."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "install_path": "/var/mobile/Containers/Data/Application/UUID",
                "message": "Installation completed successfully",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_ipa_install_confirm(
                        ipa_path=ipa_path,
                        preview_token=token,
                    )

        assert isinstance(result, IPAInstallConfirmOutput)
        assert result.success is True
        assert result.bundle_id == "com.example.app"
        assert result.install_path == "/var/mobile/Containers/Data/Application/UUID"

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_invalid_token(self, mock_client, token_manager):
        """Test installation fails with invalid/expired token."""
        ipa_path = "/var/mobile/Documents/app.ipa"

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_ipa_install_confirm(
                            ipa_path=ipa_path,
                            preview_token="invalid_token",
                        )

        assert exc_info.value.code == ErrorCode.PREVIEW_TOKEN_INVALID

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_wrong_path(self, mock_client, token_manager):
        """Test installation fails when path doesn't match token."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        different_path = "/var/mobile/Documents/other.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_ipa_install_confirm(
                            ipa_path=different_path,
                            preview_token=token,
                        )

        assert exc_info.value.code == ErrorCode.PREVIEW_TOKEN_INVALID

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_token_reused(self, mock_client, token_manager):
        """Test installation fails when token is used twice."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "install_path": "/var/mobile/Containers/Data/Application/UUID",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result1 = await vphone_ipa_install_confirm(
                        ipa_path=ipa_path,
                        preview_token=token,
                    )

        assert result1.success is True

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_ipa_install_confirm(
                            ipa_path=ipa_path,
                            preview_token=token,
                        )

        assert exc_info.value.code == ErrorCode.PREVIEW_TOKEN_INVALID

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_invalid_path(self, mock_client, token_manager):
        """Test installation raises PathSecurityError for blocked path."""
        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(PathSecurityError) as exc_info:
                        await vphone_ipa_install_confirm(
                            ipa_path="/System/app.ipa",
                            preview_token="pv_1234567890_abcdef1234567890abcdef1234567890_abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
                        )

        assert exc_info.value.code == ErrorCode.FORBIDDEN_PATH

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_not_connected(self, mock_client, token_manager):
        """Test installation raises error when not connected."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch(
                "vphone_mcp.server._ensure_connected",
                side_effect=NotConnectedError("Not connected to bridge"),
            ):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(NotConnectedError):
                        await vphone_ipa_install_confirm(
                            ipa_path=ipa_path,
                            preview_token=token,
                        )

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_xpc_not_available(
        self, mock_client, token_manager
    ):
        """Test installation handles XPC_NOT_AVAILABLE error."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        mock_client.request.return_value = MagicMock(
            payload={
                "success": False,
                "error_code": ErrorCode.XPC_NOT_AVAILABLE.value,
                "message": "Installation service is not available",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_ipa_install_confirm(
                            ipa_path=ipa_path,
                            preview_token=token,
                        )

        assert exc_info.value.code == ErrorCode.XPC_NOT_AVAILABLE

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_install_failed(self, mock_client, token_manager):
        """Test installation handles IPA_INSTALL_FAILED error."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        mock_client.request.return_value = MagicMock(
            payload={
                "success": False,
                "error_code": ErrorCode.IPA_INSTALL_FAILED.value,
                "message": "Failed to install IPA: code signature invalid",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    with pytest.raises(VPhoneError) as exc_info:
                        await vphone_ipa_install_confirm(
                            ipa_path=ipa_path,
                            preview_token=token,
                        )

        assert exc_info.value.code == ErrorCode.IPA_INSTALL_FAILED

    @pytest.mark.asyncio
    async def test_ipa_install_confirm_token_invalidated(
        self, mock_client, token_manager
    ):
        """Test token is invalidated after successful use."""
        ipa_path = "/var/mobile/Documents/app.ipa"
        token, _ = token_manager.generate_token("ipa_install", ipa_path)

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "install_path": "/var/mobile/Containers/Data/Application/UUID",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    await vphone_ipa_install_confirm(
                        ipa_path=ipa_path,
                        preview_token=token,
                    )

        is_valid, error = token_manager.validate_token(token, "ipa_install", ipa_path)
        assert is_valid is False
        assert error is not None
        assert "already been used" in error.lower()


class TestIPAInstallFlow:
    """Tests for complete IPA installation flow."""

    @pytest.mark.asyncio
    async def test_complete_ipa_install_flow(self, mock_client, token_manager):
        """Test complete preview -> confirm flow."""
        ipa_path = "/var/mobile/Documents/app.ipa"

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "1.0.0",
                "size_bytes": 10485760,
                "would_overwrite": False,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    preview_result = await vphone_ipa_install_preview(
                        ipa_path=ipa_path,
                        registration="User",
                    )

        assert isinstance(preview_result, IPAInstallPreviewOutput)
        assert preview_result.bundle_id == "com.example.app"

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "install_path": "/var/mobile/Containers/Data/Application/UUID",
                "message": "Installation completed successfully",
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    confirm_result = await vphone_ipa_install_confirm(
                        ipa_path=ipa_path,
                        preview_token=preview_result.preview_token,
                    )

        assert isinstance(confirm_result, IPAInstallConfirmOutput)
        assert confirm_result.success is True
        assert confirm_result.bundle_id == "com.example.app"

    @pytest.mark.asyncio
    async def test_ipa_install_with_overwrite_warning(self, mock_client, token_manager):
        """Test preview shows overwrite warning for existing app."""
        ipa_path = "/var/mobile/Documents/app.ipa"

        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "2.0.0",
                "size_bytes": 20971520,
                "would_overwrite": True,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    preview_result = await vphone_ipa_install_preview(
                        ipa_path=ipa_path,
                        registration="User",
                    )

        assert preview_result.would_overwrite is True
        assert preview_result.version == "2.0.0"

    @pytest.mark.asyncio
    async def test_ipa_install_case_insensitive_registration(
        self, mock_client, token_manager
    ):
        """Test registration type is case-insensitive."""
        mock_client.request.return_value = MagicMock(
            payload={
                "success": True,
                "bundle_id": "com.example.app",
                "app_name": "Example App",
                "version": "1.0.0",
                "size_bytes": 10485760,
            }
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch("vphone_mcp.server._ensure_connected", new_callable=AsyncMock):
                with patch(
                    "vphone_mcp.server._get_token_manager", return_value=token_manager
                ):
                    result = await vphone_ipa_install_preview(
                        ipa_path="/var/mobile/Documents/app.ipa",
                        registration="system",
                    )

        call_args = mock_client.request.call_args
        assert call_args[0][1]["registration"] == IPARegistration.SYSTEM.value
