"""
Tests for Location tools: vphone_set_location, vphone_stop_location.
"""


import pytest
from unittest.mock import AsyncMock, patch

from vphone_mcp.bridge.client import BridgeClient
from vphone_mcp.bridge.protocol import BridgeResponse
from vphone_mcp.models.enums import ConnectionState, MessageType, ResponseType
from vphone_mcp.errors.exceptions import (
    NotConnectedError,
    ConnectionUnavailableError,
    ConnectionError,
    ConnectionLostError,
    RequestTimeoutError,
)
from vphone_mcp.state.machine import StateMachine


class TestSetLocationTool:
    """Tests for vphone_set_location tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_set_location_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_set_location raises error when not connected."""
        from vphone_mcp.server import vphone_set_location

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_set_location(latitude=45.5, longitude=-73.5)

    @pytest.mark.asyncio
    async def test_set_location_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_set_location raises error when reconnecting."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_set_location(latitude=45.5, longitude=-73.5)

    @pytest.mark.asyncio
    async def test_set_location_success_minimal(
        self, mock_client: BridgeClient
    ) -> None:
        """Test successful vphone_set_location with minimal parameters."""
        from vphone_mcp.server import vphone_set_location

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
                result = await vphone_set_location(
                    latitude=45.5,
                    longitude=-73.5,
                    altitude=0.0,
                    horizontal_accuracy=5.0,
                    vertical_accuracy=5.0,
                    speed=0.0,
                    course=0.0,
                )

                assert result.success
                assert result.latitude == 45.5
                assert result.longitude == -73.5

                call_args = mock_request.call_args
                assert call_args[0][0] == MessageType.LOCATION
                payload = call_args[0][1]
                assert payload["lat"] == 45.5
                assert payload["lon"] == -73.5
                assert payload["alt"] == 0.0
                assert payload["hacc"] == 5.0
                assert payload["vacc"] == 5.0
                assert payload["speed"] == 0.0
                assert payload["course"] == 0.0
                assert "ts" in payload

    @pytest.mark.asyncio
    async def test_set_location_success_all_parameters(
        self, mock_client: BridgeClient
    ) -> None:
        """Test successful vphone_set_location with all parameters."""
        from vphone_mcp.server import vphone_set_location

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
                result = await vphone_set_location(
                    latitude=37.7749,
                    longitude=-122.4194,
                    altitude=10.0,
                    horizontal_accuracy=3.0,
                    vertical_accuracy=4.0,
                    speed=5.5,
                    course=180.0,
                    timestamp=1700000000.0,
                )

                assert result.success
                assert result.latitude == 37.7749
                assert result.longitude == -122.4194

                call_args = mock_request.call_args
                assert call_args[0][0] == MessageType.LOCATION
                payload = call_args[0][1]
                assert payload["lat"] == 37.7749
                assert payload["lon"] == -122.4194
                assert payload["alt"] == 10.0
                assert payload["hacc"] == 3.0
                assert payload["vacc"] == 4.0
                assert payload["speed"] == 5.5
                assert payload["course"] == 180.0
                assert payload["ts"] == 1700000000.0

    @pytest.mark.asyncio
    async def test_set_location_boundary_latitude_min(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with minimum latitude (-90.0)."""
        from vphone_mcp.server import vphone_set_location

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
            ):
                result = await vphone_set_location(latitude=-90.0, longitude=0.0)
                assert result.success
                assert result.latitude == -90.0

    @pytest.mark.asyncio
    async def test_set_location_boundary_latitude_max(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with maximum latitude (90.0)."""
        from vphone_mcp.server import vphone_set_location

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
            ):
                result = await vphone_set_location(latitude=90.0, longitude=0.0)
                assert result.success
                assert result.latitude == 90.0

    @pytest.mark.asyncio
    async def test_set_location_boundary_longitude_min(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with minimum longitude (-180.0)."""
        from vphone_mcp.server import vphone_set_location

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
            ):
                result = await vphone_set_location(latitude=0.0, longitude=-180.0)
                assert result.success
                assert result.longitude == -180.0

    @pytest.mark.asyncio
    async def test_set_location_boundary_longitude_max(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with maximum longitude (180.0)."""
        from vphone_mcp.server import vphone_set_location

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
            ):
                result = await vphone_set_location(latitude=0.0, longitude=180.0)
                assert result.success
                assert result.longitude == 180.0

    @pytest.mark.asyncio
    async def test_set_location_boundary_course_min(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with minimum course (0.0)."""
        from vphone_mcp.server import vphone_set_location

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
            ):
                result = await vphone_set_location(
                    latitude=0.0, longitude=0.0, course=0.0
                )
                assert result.success

    @pytest.mark.asyncio
    async def test_set_location_boundary_course_near_max(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with course near maximum (359.99)."""
        from vphone_mcp.server import vphone_set_location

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
            ):
                result = await vphone_set_location(
                    latitude=0.0, longitude=0.0, course=359.99
                )
                assert result.success

    @pytest.mark.asyncio
    async def test_set_location_failure_response(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location with failure response."""
        from vphone_mcp.server import vphone_set_location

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
                result = await vphone_set_location(latitude=45.5, longitude=-73.5)
                assert not result.success


class TestSetLocationValidation:
    """Tests for vphone_set_location parameter validation."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_set_location_invalid_latitude_too_low(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects latitude below -90.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=-91.0, longitude=0.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_latitude_too_high(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects latitude above 90.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=91.0, longitude=0.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_longitude_too_low(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects longitude below -180.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=-181.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_longitude_too_high(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects longitude above 180.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=181.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_course_negative(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects negative course."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, course=-1.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_course_360(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects course of exactly 360.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, course=360.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_course_above_360(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects course above 360.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, course=400.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_altitude_too_low(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects altitude below -500.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, altitude=-501.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_altitude_too_high(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects altitude above 10000.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, altitude=10001.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_speed_negative(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects negative speed."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, speed=-1.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_speed_too_high(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects speed above 1000.0."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, speed=1001.0)

    @pytest.mark.asyncio
    async def test_set_location_invalid_hacc_negative(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects negative horizontal accuracy."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(
                    latitude=0.0, longitude=0.0, horizontal_accuracy=-1.0
                )

    @pytest.mark.asyncio
    async def test_set_location_invalid_vacc_negative(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects negative vertical accuracy."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(
                    latitude=0.0, longitude=0.0, vertical_accuracy=-1.0
                )

    @pytest.mark.asyncio
    async def test_set_location_invalid_timestamp_negative(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location rejects negative timestamp."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(Exception):
                await vphone_set_location(latitude=0.0, longitude=0.0, timestamp=-1.0)


class TestStopLocationTool:
    """Tests for vphone_stop_location tool."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_stop_location_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_stop_location raises error when not connected."""
        from vphone_mcp.server import vphone_stop_location

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_stop_location()

    @pytest.mark.asyncio
    async def test_stop_location_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_stop_location raises error when reconnecting."""
        from vphone_mcp.server import vphone_stop_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_stop_location()

    @pytest.mark.asyncio
    async def test_stop_location_success(self, mock_client: BridgeClient) -> None:
        """Test successful vphone_stop_location."""
        from vphone_mcp.server import vphone_stop_location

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
                result = await vphone_stop_location()

                assert result.success
                mock_request.assert_called_once_with(MessageType.LOCATION_STOP, {})

    @pytest.mark.asyncio
    async def test_stop_location_failure_response(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_stop_location with failure response."""
        from vphone_mcp.server import vphone_stop_location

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
                result = await vphone_stop_location()
                assert not result.success


class TestSetLocationStateValidation:
    """Tests for vphone_set_location state validation paths."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_set_location_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_set_location raises error when in ERROR state."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.set_error(ConnectionError("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_set_location(latitude=45.5, longitude=-73.5)

    @pytest.mark.asyncio
    async def test_set_location_connecting_state(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_set_location(latitude=45.5, longitude=-73.5)


class TestStopLocationStateValidation:
    """Tests for vphone_stop_location state validation paths."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_stop_location_error_state(self, mock_client: BridgeClient) -> None:
        """Test vphone_stop_location raises error when in ERROR state."""
        from vphone_mcp.server import vphone_stop_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.set_error(ConnectionError("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionError, match="error state"):
                await vphone_stop_location()

    @pytest.mark.asyncio
    async def test_stop_location_connecting_state(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_stop_location raises error when in CONNECTING state."""
        from vphone_mcp.server import vphone_stop_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await vphone_stop_location()


class TestSetLocationConnectionLost:
    """Tests for vphone_set_location connection lost handling."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_set_location_connection_lost(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location handles connection lost during request."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError(
                    "Connection lost during request"
                )

                with pytest.raises(ConnectionLostError, match="Connection lost"):
                    await vphone_set_location(latitude=45.5, longitude=-73.5)

    @pytest.mark.asyncio
    async def test_set_location_request_timeout(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_set_location handles request timeout."""
        from vphone_mcp.server import vphone_set_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = RequestTimeoutError("Request timed out")

                with pytest.raises(RequestTimeoutError, match="timed out"):
                    await vphone_set_location(latitude=45.5, longitude=-73.5)


class TestStopLocationConnectionLost:
    """Tests for vphone_stop_location connection lost handling."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_stop_location_connection_lost(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_stop_location handles connection lost during request."""
        from vphone_mcp.server import vphone_stop_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = ConnectionLostError(
                    "Connection lost during request"
                )

                with pytest.raises(ConnectionLostError, match="Connection lost"):
                    await vphone_stop_location()

    @pytest.mark.asyncio
    async def test_stop_location_request_timeout(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_stop_location handles request timeout."""
        from vphone_mcp.server import vphone_stop_location

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with patch.object(
                mock_client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.side_effect = RequestTimeoutError("Request timed out")

                with pytest.raises(RequestTimeoutError, match="timed out"):
                    await vphone_stop_location()


class TestSetLocationInputModel:
    """Tests for SetLocationInput model validation."""

    def test_valid_minimal_input(self) -> None:
        """Test SetLocationInput with minimal required fields."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=45.5, longitude=-73.5)
        assert location.latitude == 45.5
        assert location.longitude == -73.5
        assert location.altitude == 0.0
        assert location.horizontal_accuracy == 5.0
        assert location.vertical_accuracy == 10.0
        assert location.speed == 0.0
        assert location.course == 0.0

    def test_valid_all_fields(self) -> None:
        """Test SetLocationInput with all fields."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(
            latitude=37.7749,
            longitude=-122.4194,
            altitude=100.0,
            horizontal_accuracy=10.0,
            vertical_accuracy=15.0,
            speed=25.5,
            course=180.0,
        )
        assert location.latitude == 37.7749
        assert location.longitude == -122.4194
        assert location.altitude == 100.0
        assert location.horizontal_accuracy == 10.0
        assert location.vertical_accuracy == 15.0
        assert location.speed == 25.5
        assert location.course == 180.0

    def test_latitude_boundary_min(self) -> None:
        """Test SetLocationInput accepts latitude -90.0."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=-90.0, longitude=0.0)
        assert location.latitude == -90.0

    def test_latitude_boundary_max(self) -> None:
        """Test SetLocationInput accepts latitude 90.0."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=90.0, longitude=0.0)
        assert location.latitude == 90.0

    def test_longitude_boundary_min(self) -> None:
        """Test SetLocationInput accepts longitude -180.0."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=0.0, longitude=-180.0)
        assert location.longitude == -180.0

    def test_longitude_boundary_max(self) -> None:
        """Test SetLocationInput accepts longitude 180.0."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=0.0, longitude=180.0)
        assert location.longitude == 180.0

    def test_course_boundary_min(self) -> None:
        """Test SetLocationInput accepts course 0.0."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=0.0, longitude=0.0, course=0.0)
        assert location.course == 0.0

    def test_course_boundary_near_max(self) -> None:
        """Test SetLocationInput accepts course just below 360.0."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=0.0, longitude=0.0, course=359.999)
        assert location.course == 359.999

    def test_invalid_latitude_too_low(self) -> None:
        """Test SetLocationInput rejects latitude below -90.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=-91.0, longitude=0.0)

    def test_invalid_latitude_too_high(self) -> None:
        """Test SetLocationInput rejects latitude above 90.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=91.0, longitude=0.0)

    def test_invalid_longitude_too_low(self) -> None:
        """Test SetLocationInput rejects longitude below -180.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=-181.0)

    def test_invalid_longitude_too_high(self) -> None:
        """Test SetLocationInput rejects longitude above 180.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=181.0)

    def test_invalid_course_negative(self) -> None:
        """Test SetLocationInput rejects negative course."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, course=-1.0)

    def test_invalid_course_360(self) -> None:
        """Test SetLocationInput rejects course of exactly 360.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, course=360.0)

    def test_invalid_course_above_360(self) -> None:
        """Test SetLocationInput rejects course above 360.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, course=400.0)

    def test_invalid_altitude_too_low(self) -> None:
        """Test SetLocationInput rejects altitude below -500.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, altitude=-501.0)

    def test_invalid_altitude_too_high(self) -> None:
        """Test SetLocationInput rejects altitude above 10000.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, altitude=10001.0)

    def test_invalid_speed_negative(self) -> None:
        """Test SetLocationInput rejects negative speed."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, speed=-1.0)

    def test_invalid_speed_too_high(self) -> None:
        """Test SetLocationInput rejects speed above 1000.0."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, speed=1001.0)

    def test_invalid_horizontal_accuracy_negative(self) -> None:
        """Test SetLocationInput rejects negative horizontal accuracy."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, horizontal_accuracy=-1.0)

    def test_invalid_vertical_accuracy_negative(self) -> None:
        """Test SetLocationInput rejects negative vertical accuracy."""
        from vphone_mcp.models.inputs import SetLocationInput
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SetLocationInput(latitude=0.0, longitude=0.0, vertical_accuracy=-1.0)

    def test_frozen_model(self) -> None:
        """Test SetLocationInput is frozen (immutable)."""
        from vphone_mcp.models.inputs import SetLocationInput

        location = SetLocationInput(latitude=45.5, longitude=-73.5)
        with pytest.raises(Exception):
            location.latitude = 50.0


class TestStopLocationInputModel:
    """Tests for StopLocationInput model."""

    def test_valid_input(self) -> None:
        """Test StopLocationInput creation."""
        from vphone_mcp.models.inputs import StopLocationInput

        stop = StopLocationInput()
        assert stop is not None

    def test_frozen_model(self) -> None:
        """Test StopLocationInput is frozen (immutable)."""
        from vphone_mcp.models.inputs import StopLocationInput

        stop = StopLocationInput()
        with pytest.raises(Exception):
            stop.dummy = "test"


class TestSetLocationOutputModel:
    """Tests for SetLocationOutput model."""

    def test_valid_output(self) -> None:
        """Test SetLocationOutput creation."""
        from vphone_mcp.models.outputs import SetLocationOutput

        output = SetLocationOutput(success=True, latitude=45.5, longitude=-73.5)
        assert output.success
        assert output.latitude == 45.5
        assert output.longitude == -73.5

    def test_frozen_model(self) -> None:
        """Test SetLocationOutput is frozen (immutable)."""
        from vphone_mcp.models.outputs import SetLocationOutput

        output = SetLocationOutput(success=True, latitude=45.5, longitude=-73.5)
        with pytest.raises(Exception):
            output.success = False


class TestStopLocationOutputModel:
    """Tests for StopLocationOutput model."""

    def test_valid_output(self) -> None:
        """Test StopLocationOutput creation."""
        from vphone_mcp.models.outputs import StopLocationOutput

        output = StopLocationOutput(success=True)
        assert output.success

    def test_frozen_model(self) -> None:
        """Test StopLocationOutput is frozen (immutable)."""
        from vphone_mcp.models.outputs import StopLocationOutput

        output = StopLocationOutput(success=True)
        with pytest.raises(Exception):
            output.success = False
