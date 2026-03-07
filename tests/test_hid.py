"""
Tests for HID tools: vphone_hid_press, vphone_hid_down, vphone_hid_up,
vphone_home, vphone_power, vphone_volume_up, vphone_volume_down.
"""

import pytest
from unittest.mock import AsyncMock, patch

from vphone_mcp.bridge.client import BridgeClient
from vphone_mcp.bridge.protocol import BridgeResponse
from vphone_mcp.models.enums import (
    ConnectionState,
    HIDPage,
    HIDUsage,
    MessageType,
    ResponseType,
)
from vphone_mcp.errors.exceptions import NotConnectedError, ConnectionUnavailableError
from vphone_mcp.state.machine import StateMachine


class TestHIDEnums:
    """Tests for HID enum constants."""

    def test_hid_page_consumer(self) -> None:
        """Test HIDPage.CONSUMER value."""
        assert HIDPage.CONSUMER == 0x0C

    def test_hid_page_keyboard(self) -> None:
        """Test HIDPage.KEYBOARD value."""
        assert HIDPage.KEYBOARD == 0x07

    def test_hid_usage_power(self) -> None:
        """Test HIDUsage.POWER value."""
        assert HIDUsage.POWER == 0x30

    def test_hid_usage_home(self) -> None:
        """Test HIDUsage.HOME value."""
        assert HIDUsage.HOME == 0x40

    def test_hid_usage_volume_up(self) -> None:
        """Test HIDUsage.VOLUME_UP value."""
        assert HIDUsage.VOLUME_UP == 0xE9

    def test_hid_usage_volume_down(self) -> None:
        """Test HIDUsage.VOLUME_DOWN value."""
        assert HIDUsage.VOLUME_DOWN == 0xEA


class TestHIDPressTool:
    """Tests for vphone_hid_press tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_hid_press_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_press raises error when not connected."""
        from vphone_mcp.server import vphone_hid_press

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_press_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_press raises error when reconnecting."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_press_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_hid_press."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_hid_press(
                    page=HIDPage.CONSUMER, usage=HIDUsage.HOME
                )

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.HOME},
                )

    @pytest.mark.asyncio
    async def test_hid_press_with_keyboard_page(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_press with keyboard page."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_hid_press(page=HIDPage.KEYBOARD, usage=0x04)

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.KEYBOARD, "usage": 0x04},
                )

    @pytest.mark.asyncio
    async def test_hid_press_failure(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_press with failure response."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": False},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_hid_press(
                    page=HIDPage.CONSUMER, usage=HIDUsage.POWER
                )

                assert not result.success


class TestHIDDownTool:
    """Tests for vphone_hid_down tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_hid_down_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_down raises error when not connected."""
        from vphone_mcp.server import vphone_hid_down

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_hid_down(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_down_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_down raises error when reconnecting."""
        from vphone_mcp.server import vphone_hid_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_hid_down(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_down_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_hid_down."""
        from vphone_mcp.server import vphone_hid_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_hid_down(
                    page=HIDPage.CONSUMER, usage=HIDUsage.HOME
                )

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.HOME, "down": True},
                )

    @pytest.mark.asyncio
    async def test_hid_down_with_power(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_down with power button."""
        from vphone_mcp.server import vphone_hid_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_hid_down(
                    page=HIDPage.CONSUMER, usage=HIDUsage.POWER
                )

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.POWER, "down": True},
                )


class TestHIDUpTool:
    """Tests for vphone_hid_up tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_hid_up_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_up raises error when not connected."""
        from vphone_mcp.server import vphone_hid_up

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_up_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_up raises error when reconnecting."""
        from vphone_mcp.server import vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_up_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_hid_up."""
        from vphone_mcp.server import vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.HOME, "down": False},
                )

    @pytest.mark.asyncio
    async def test_hid_up_with_volume(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_up with volume button."""
        from vphone_mcp.server import vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_hid_up(
                    page=HIDPage.CONSUMER, usage=HIDUsage.VOLUME_UP
                )

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {
                        "page": HIDPage.CONSUMER,
                        "usage": HIDUsage.VOLUME_UP,
                        "down": False,
                    },
                )


class TestHomeTool:
    """Tests for vphone_home convenience tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_home_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_home raises error when not connected."""
        from vphone_mcp.server import vphone_home

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_home()

    @pytest.mark.asyncio
    async def test_home_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_home raises error when reconnecting."""
        from vphone_mcp.server import vphone_home

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_home()

    @pytest.mark.asyncio
    async def test_home_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_home."""
        from vphone_mcp.server import vphone_home

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_home()

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.HOME},
                )

    @pytest.mark.asyncio
    async def test_home_uses_correct_constants(self, mock_client: BridgeClient) -> None:
        """Test that vphone_home uses correct HID constants."""
        from vphone_mcp.server import vphone_home

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_home()

                call_args = mock_request.call_args
                assert call_args[0][1]["page"] == 0x0C
                assert call_args[0][1]["usage"] == 0x40


class TestPowerTool:
    """Tests for vphone_power convenience tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_power_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_power raises error when not connected."""
        from vphone_mcp.server import vphone_power

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_power()

    @pytest.mark.asyncio
    async def test_power_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_power raises error when reconnecting."""
        from vphone_mcp.server import vphone_power

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_power()

    @pytest.mark.asyncio
    async def test_power_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_power."""
        from vphone_mcp.server import vphone_power

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_power()

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.POWER},
                )

    @pytest.mark.asyncio
    async def test_power_uses_correct_constants(
        self, mock_client: BridgeClient
    ) -> None:
        """Test that vphone_power uses correct HID constants."""
        from vphone_mcp.server import vphone_power

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_power()

                call_args = mock_request.call_args
                assert call_args[0][1]["page"] == 0x0C
                assert call_args[0][1]["usage"] == 0x30


class TestVolumeUpTool:
    """Tests for vphone_volume_up convenience tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_volume_up_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_up raises error when not connected."""
        from vphone_mcp.server import vphone_volume_up

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_volume_up()

    @pytest.mark.asyncio
    async def test_volume_up_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_up raises error when reconnecting."""
        from vphone_mcp.server import vphone_volume_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_volume_up()

    @pytest.mark.asyncio
    async def test_volume_up_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_volume_up."""
        from vphone_mcp.server import vphone_volume_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_volume_up()

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.VOLUME_UP},
                )

    @pytest.mark.asyncio
    async def test_volume_up_uses_correct_constants(
        self, mock_client: BridgeClient
    ) -> None:
        """Test that vphone_volume_up uses correct HID constants."""
        from vphone_mcp.server import vphone_volume_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_volume_up()

                call_args = mock_request.call_args
                assert call_args[0][1]["page"] == 0x0C
                assert call_args[0][1]["usage"] == 0xE9


class TestVolumeDownTool:
    """Tests for vphone_volume_down convenience tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_volume_down_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_down raises error when not connected."""
        from vphone_mcp.server import vphone_volume_down

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_volume_down()

    @pytest.mark.asyncio
    async def test_volume_down_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_down raises error when reconnecting."""
        from vphone_mcp.server import vphone_volume_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_volume_down()

    @pytest.mark.asyncio
    async def test_volume_down_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_volume_down."""
        from vphone_mcp.server import vphone_volume_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                result = await vphone_volume_down()

                assert result.success
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": HIDUsage.VOLUME_DOWN},
                )

    @pytest.mark.asyncio
    async def test_volume_down_uses_correct_constants(
        self, mock_client: BridgeClient
    ) -> None:
        """Test that vphone_volume_down uses correct HID constants."""
        from vphone_mcp.server import vphone_volume_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_volume_down()

                call_args = mock_request.call_args
                assert call_args[0][1]["page"] == 0x0C
                assert call_args[0][1]["usage"] == 0xEA


class TestHIDToolIntegration:
    """Integration tests for HID tools."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_press_down_up_sequence(self, mock_client: BridgeClient) -> None:
        """Test a complete press-down-up sequence."""
        from vphone_mcp.server import vphone_hid_down, vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                down_result = await vphone_hid_down(
                    page=HIDPage.CONSUMER, usage=HIDUsage.HOME
                )
                up_result = await vphone_hid_up(
                    page=HIDPage.CONSUMER, usage=HIDUsage.HOME
                )

                assert down_result.success
                assert up_result.success

                assert mock_request.call_count == 2
                down_call = mock_request.call_args_list[0]
                up_call = mock_request.call_args_list[1]

                assert down_call[0][1]["down"] is True
                assert up_call[0][1]["down"] is False

    @pytest.mark.asyncio
    async def test_all_convenience_tools_use_same_page(
        self, mock_client: BridgeClient
    ) -> None:
        """Test that all convenience tools use Consumer page."""
        from vphone_mcp.server import (
            vphone_home,
            vphone_power,
            vphone_volume_up,
            vphone_volume_down,
        )

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        tools = [vphone_home, vphone_power, vphone_volume_up, vphone_volume_down]

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            for tool in tools:
                with patch.object(
                    mock_client,
                    "request",
                    new_callable=AsyncMock,
                    return_value=mock_response,
                ) as mock_request:
                    await tool()

                    call_args = mock_request.call_args
                    assert call_args[0][1]["page"] == HIDPage.CONSUMER

    @pytest.mark.asyncio
    async def test_hid_press_no_down_field(self, mock_client: BridgeClient) -> None:
        """Test that vphone_hid_press does not include 'down' field."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

                call_args = mock_request.call_args
                assert "down" not in call_args[0][1]


class TestHIDErrorHandling:
    """Tests for HID tool error handling paths."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_hid_press_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_press raises error when in ERROR state."""
        from vphone_mcp.server import vphone_hid_press
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_press_connecting_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_press raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_down_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_down raises error when in ERROR state."""
        from vphone_mcp.server import vphone_hid_down
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_hid_down(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_down_connecting_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_down raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_hid_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_hid_down(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_up_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_up raises error when in ERROR state."""
        from vphone_mcp.server import vphone_hid_up
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_up_connecting_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_up raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_home_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_home raises error when in ERROR state."""
        from vphone_mcp.server import vphone_home
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_home()

    @pytest.mark.asyncio
    async def test_home_connecting_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_home raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_home

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_home()

    @pytest.mark.asyncio
    async def test_power_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_power raises error when in ERROR state."""
        from vphone_mcp.server import vphone_power
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_power()

    @pytest.mark.asyncio
    async def test_power_connecting_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_power raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_power

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_power()

    @pytest.mark.asyncio
    async def test_volume_up_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_up raises error when in ERROR state."""
        from vphone_mcp.server import vphone_volume_up
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_volume_up()

    @pytest.mark.asyncio
    async def test_volume_up_connecting_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_up raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_volume_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_volume_up()

    @pytest.mark.asyncio
    async def test_volume_down_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_down raises error when in ERROR state."""
        from vphone_mcp.server import vphone_volume_down
        from vphone_mcp.errors.exceptions import ConnectionError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.set_error(Exception("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_volume_down()

    @pytest.mark.asyncio
    async def test_volume_down_connecting_state(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_volume_down raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_volume_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_volume_down()


class TestHIDConnectionLost:
    """Tests for HID tools during connection lost scenarios."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_hid_press_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_press handles connection lost during request."""
        from vphone_mcp.server import vphone_hid_press
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_down_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_down handles connection lost during request."""
        from vphone_mcp.server import vphone_hid_down
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_hid_down(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_hid_up_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_hid_up handles connection lost during request."""
        from vphone_mcp.server import vphone_hid_up
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

    @pytest.mark.asyncio
    async def test_home_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_home handles connection lost during request."""
        from vphone_mcp.server import vphone_home
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_home()

    @pytest.mark.asyncio
    async def test_power_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_power handles connection lost during request."""
        from vphone_mcp.server import vphone_power
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_power()

    @pytest.mark.asyncio
    async def test_volume_up_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_up handles connection lost during request."""
        from vphone_mcp.server import vphone_volume_up
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_volume_up()

    @pytest.mark.asyncio
    async def test_volume_down_connection_lost(self, mock_client: BridgeClient) -> None:
        """Test vphone_volume_down handles connection lost during request."""
        from vphone_mcp.server import vphone_volume_down
        from vphone_mcp.errors.exceptions import ConnectionLostError

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError("Connection lost")

                with pytest.raises(ConnectionLostError):
                    await vphone_volume_down()


class TestHIDClientCreation:
    """Tests for HID tools creating client when needed."""

    @pytest.mark.asyncio
    async def test_hid_press_creates_client(self) -> None:
        """Test that vphone_hid_press creates client when needed."""
        from vphone_mcp.server import _get_client

        with patch("vphone_mcp.server._client", None):
            client = _get_client()
            assert client is not None
            assert isinstance(client, BridgeClient)

    @pytest.mark.asyncio
    async def test_get_client_returns_same_instance(self) -> None:
        """Test that _get_client returns the same instance."""
        from vphone_mcp.server import _get_client

        client1 = _get_client()
        client2 = _get_client()
        assert client1 is client2


class TestHIDEdgeCases:
    """Tests for HID tool edge cases."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_hid_press_missing_success_field(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_press handles missing success field."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_hid_press(
                    page=HIDPage.CONSUMER, usage=HIDUsage.HOME
                )
                assert result.success is False

    @pytest.mark.asyncio
    async def test_hid_down_missing_success_field(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_down handles missing success field."""
        from vphone_mcp.server import vphone_hid_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_hid_down(
                    page=HIDPage.CONSUMER, usage=HIDUsage.HOME
                )
                assert result.success is False

    @pytest.mark.asyncio
    async def test_hid_up_missing_success_field(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_up handles missing success field."""
        from vphone_mcp.server import vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_hid_up(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)
                assert result.success is False

    @pytest.mark.asyncio
    async def test_home_missing_success_field(self, mock_client: BridgeClient) -> None:
        """Test vphone_home handles missing success field."""
        from vphone_mcp.server import vphone_home

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_home()
                assert result.success is False

    @pytest.mark.asyncio
    async def test_power_missing_success_field(self, mock_client: BridgeClient) -> None:
        """Test vphone_power handles missing success field."""
        from vphone_mcp.server import vphone_power

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_power()
                assert result.success is False

    @pytest.mark.asyncio
    async def test_volume_up_missing_success_field(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_volume_up handles missing success field."""
        from vphone_mcp.server import vphone_volume_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_volume_up()
                assert result.success is False

    @pytest.mark.asyncio
    async def test_volume_down_missing_success_field(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_volume_down handles missing success field."""
        from vphone_mcp.server import vphone_volume_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ):
                result = await vphone_volume_down()
                assert result.success is False

    @pytest.mark.asyncio
    async def test_hid_press_boundary_page_values(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_press with boundary page values."""
        from vphone_mcp.server import vphone_hid_press

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_hid_press(page=0, usage=0)
                mock_request.assert_called_once_with(
                    MessageType.HID, {"page": 0, "usage": 0}
                )

                mock_request.reset_mock()
                await vphone_hid_press(page=65535, usage=65535)
                mock_request.assert_called_once_with(
                    MessageType.HID, {"page": 65535, "usage": 65535}
                )

    @pytest.mark.asyncio
    async def test_hid_down_boundary_usage_values(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_down with boundary usage values."""
        from vphone_mcp.server import vphone_hid_down

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_hid_down(page=HIDPage.CONSUMER, usage=0)
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": 0, "down": True},
                )

                mock_request.reset_mock()
                await vphone_hid_down(page=HIDPage.CONSUMER, usage=65535)
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": 65535, "down": True},
                )

    @pytest.mark.asyncio
    async def test_hid_up_boundary_usage_values(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_hid_up with boundary usage values."""
        from vphone_mcp.server import vphone_hid_up

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = BridgeResponse(
            type=ResponseType.OK,
            id="test-id",
            payload={"success": True},
        )

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client,
                "request",
                new_callable=AsyncMock,
                return_value=mock_response,
            ) as mock_request:
                await vphone_hid_up(page=HIDPage.CONSUMER, usage=0)
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": 0, "down": False},
                )

                mock_request.reset_mock()
                await vphone_hid_up(page=HIDPage.CONSUMER, usage=65535)
                mock_request.assert_called_once_with(
                    MessageType.HID,
                    {"page": HIDPage.CONSUMER, "usage": 65535, "down": False},
                )
