"""
Tests for connection tools: vphone_connect, vphone_disconnect, vphone_status, vphone_ping, vphone_version.
"""

import asyncio
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from vphone_mcp.bridge.client import BridgeClient, VPHONE_API_TOKEN_ENV
from vphone_mcp.bridge.protocol import HelloResponse
from vphone_mcp.models.enums import ConnectionState, Feature, MessageType
from vphone_mcp.errors.exceptions import (
    NotConnectedError,
    ConnectionUnavailableError,
    ConnectionError,
    ConnectionLostError,
)
from vphone_mcp.state.machine import StateMachine


class TestBridgeClientStateValidation:
    """Tests for BridgeClient state validation."""

    def test_initial_state_is_disconnected(self) -> None:
        """Test that client starts in disconnected state."""
        client = BridgeClient()
        assert client.state == ConnectionState.DISCONNECTED
        assert not client.connected

    def test_state_machine_integration(self) -> None:
        """Test that client uses state machine for state tracking."""
        client = BridgeClient()
        assert client._state_machine is not None
        assert isinstance(client._state_machine, StateMachine)

    @pytest.mark.asyncio
    async def test_validate_state_for_request_disconnected(self) -> None:
        """Test that requests are rejected when disconnected."""
        client = BridgeClient()

        with pytest.raises(NotConnectedError, match="Not connected"):
            client._validate_state_for_request()

    @pytest.mark.asyncio
    async def test_validate_state_for_request_reconnecting(self) -> None:
        """Test that requests are rejected when reconnecting."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)
        await client._state_machine.transition(ConnectionState.RECONNECTING)

        with pytest.raises(ConnectionUnavailableError, match="reconnecting"):
            client._validate_state_for_request()

    @pytest.mark.asyncio
    async def test_validate_state_for_request_error_state(self) -> None:
        """Test that requests are rejected in error state."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.set_error(ConnectionError("Test error"))

        with pytest.raises(ConnectionError, match="error state"):
            client._validate_state_for_request()

    @pytest.mark.asyncio
    async def test_validate_state_for_request_connecting(self) -> None:
        """Test that requests are rejected when connecting."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)

        with pytest.raises(ConnectionUnavailableError, match="in progress"):
            client._validate_state_for_request()


class TestBridgeClientAuth:
    """Tests for BridgeClient authentication."""

    def test_get_auth_token_not_set(self) -> None:
        """Test that auth token returns None when not set."""
        client = BridgeClient()

        with patch.dict(os.environ, {}, clear=True):
            token = client._get_auth_token()
            assert token is None

    def test_get_auth_token_set(self) -> None:
        """Test that auth token is retrieved from environment."""
        client = BridgeClient()

        with patch.dict(os.environ, {VPHONE_API_TOKEN_ENV: "test-token-123"}):
            token = client._get_auth_token()
            assert token == "test-token-123"


class TestBridgeClientConnect:
    """Tests for BridgeClient connect functionality."""

    @pytest.mark.asyncio
    async def test_connect_already_connected(self) -> None:
        """Test that connecting when already connected returns cached response."""
        client = BridgeClient()

        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)
        client._version = 1
        client._features = [Feature.HID]

        with patch.object(client, "_connect_socket", new_callable=AsyncMock):
            response = await client.connect()

            assert response.version == 1
            assert Feature.HID in response.features

    @pytest.mark.asyncio
    async def test_connect_socket_not_found(self) -> None:
        """Test that connect raises error when socket not found."""
        client = BridgeClient(socket_path="/nonexistent/socket")

        with pytest.raises(ConnectionError, match="socket not found"):
            await client.connect()

    @pytest.mark.asyncio
    async def test_connect_sets_state_to_connected(self) -> None:
        """Test that successful connect sets state to CONNECTED."""
        client = BridgeClient()

        mock_reader = AsyncMock()
        mock_writer = AsyncMock()

        with patch.object(client, "_connect_socket", new_callable=AsyncMock):
            with patch.object(
                client, "_handshake", new_callable=AsyncMock
            ) as mock_handshake:
                mock_handshake.return_value = HelloResponse(
                    version=1,
                    features=[Feature.HID],
                )

                response = await client.connect()

                assert client.state == ConnectionState.CONNECTED
                assert response.version == 1

    @pytest.mark.asyncio
    async def test_connect_with_auth_token(self) -> None:
        """Test that connect includes auth token in handshake."""
        client = BridgeClient()

        with patch.dict(os.environ, {VPHONE_API_TOKEN_ENV: "secret-token"}):
            with patch.object(client, "_connect_socket", new_callable=AsyncMock):
                with patch.object(
                    client, "_handshake", new_callable=AsyncMock
                ) as mock_handshake:
                    mock_handshake.return_value = HelloResponse(
                        version=1,
                        features=[],
                    )

                    await client.connect()

                    assert client.state == ConnectionState.CONNECTED

    @pytest.mark.asyncio
    async def test_connect_failure_sets_error_state(self) -> None:
        """Test that connect failure sets ERROR state."""
        client = BridgeClient(socket_path="/nonexistent/socket")

        with pytest.raises(ConnectionError):
            await client.connect()

        assert client.state == ConnectionState.ERROR


class TestBridgeClientDisconnect:
    """Tests for BridgeClient disconnect functionality."""

    @pytest.mark.asyncio
    async def test_disconnect_resets_state(self) -> None:
        """Test that disconnect resets state to DISCONNECTED."""
        client = BridgeClient()

        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        await client.disconnect()

        assert client.state == ConnectionState.DISCONNECTED

    @pytest.mark.asyncio
    async def test_disconnect_cancels_pending_requests(self) -> None:
        """Test that disconnect cancels pending requests."""
        client = BridgeClient()

        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        future = asyncio.get_event_loop().create_future()
        client._pending["test-id"] = future

        await client.disconnect()

        assert future.cancelled() or future.done()
        assert len(client._pending) == 0

    @pytest.mark.asyncio
    async def test_disconnect_idempotent(self) -> None:
        """Test that disconnect can be called multiple times."""
        client = BridgeClient()

        await client.disconnect()
        await client.disconnect()

        assert client.state == ConnectionState.DISCONNECTED


class TestBridgeClientRequest:
    """Tests for BridgeClient request functionality."""

    @pytest.mark.asyncio
    async def test_request_validates_state(self) -> None:
        """Test that request validates connection state."""
        client = BridgeClient()

        with pytest.raises(NotConnectedError):
            await client.request(MessageType.PING, {})

    @pytest.mark.asyncio
    async def test_request_generates_id(self) -> None:
        """Test that request generates unique IDs."""
        id1 = BridgeClient._generate_id()
        id2 = BridgeClient._generate_id()

        assert id1 != id2
        assert len(id1) == 16
        assert all(c.isalnum() for c in id1)


class TestStateMachine:
    """Tests for StateMachine."""

    def test_initial_state(self) -> None:
        """Test that state machine starts in DISCONNECTED."""
        sm = StateMachine()
        assert sm.state == ConnectionState.DISCONNECTED

    def test_valid_transition(self) -> None:
        """Test valid state transitions."""
        sm = StateMachine()

        assert sm.can_transition_to(ConnectionState.CONNECTING)

    def test_invalid_transition(self) -> None:
        """Test invalid state transitions."""
        sm = StateMachine()

        assert not sm.can_transition_to(ConnectionState.CONNECTED)

    @pytest.mark.asyncio
    async def test_transition(self) -> None:
        """Test state transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)

        assert sm.state == ConnectionState.CONNECTING

    @pytest.mark.asyncio
    async def test_invalid_transition_raises(self) -> None:
        """Test that invalid transition raises error."""
        sm = StateMachine()

        from vphone_mcp.errors.exceptions import ProtocolError

        with pytest.raises(ProtocolError, match="Invalid state transition"):
            await sm.transition(ConnectionState.CONNECTED)

    @pytest.mark.asyncio
    async def test_set_error(self) -> None:
        """Test setting error state."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.set_error(ConnectionError("Test error"))

        assert sm.state == ConnectionState.ERROR
        assert sm.last_error is not None
        assert "Test error" in str(sm.last_error)

    def test_reset(self) -> None:
        """Test resetting state machine."""
        sm = StateMachine()

        sm._state = ConnectionState.ERROR
        sm._last_error = ConnectionError("Test")
        sm._recovery_attempts = 5

        sm.reset()

        assert sm.state == ConnectionState.DISCONNECTED
        assert sm.last_error is None
        assert sm.recovery_attempts == 0

    def test_is_connected(self) -> None:
        """Test is_connected check."""
        sm = StateMachine()

        assert not sm.is_connected()

        sm._state = ConnectionState.CONNECTED
        assert sm.is_connected()

    def test_is_reconnecting(self) -> None:
        """Test is_reconnecting check."""
        sm = StateMachine()

        assert not sm.is_reconnecting()

        sm._state = ConnectionState.RECONNECTING
        assert sm.is_reconnecting()

    def test_is_disconnected(self) -> None:
        """Test is_disconnected check."""
        sm = StateMachine()

        assert sm.is_disconnected()

        sm._state = ConnectionState.CONNECTED
        assert not sm.is_disconnected()

    @pytest.mark.asyncio
    async def test_listener_notification(self) -> None:
        """Test that listeners are notified of state changes."""
        sm = StateMachine()

        changes: list[tuple[ConnectionState, ConnectionState]] = []

        def listener(old: ConnectionState, new: ConnectionState) -> None:
            changes.append((old, new))

        sm.add_listener(listener)

        await sm.transition(ConnectionState.CONNECTING)

        assert len(changes) == 1
        assert changes[0] == (ConnectionState.DISCONNECTED, ConnectionState.CONNECTING)

    def test_remove_listener(self) -> None:
        """Test removing a listener."""
        sm = StateMachine()

        def listener(old: ConnectionState, new: ConnectionState) -> None:
            pass

        sm.add_listener(listener)
        sm.remove_listener(listener)

        assert listener not in sm._listeners


class TestConnectionTools:
    """Tests for MCP connection tools."""

    @pytest.fixture
    def mock_client(self) -> BridgeClient:
        """Create a mock bridge client."""
        client = BridgeClient()
        client._state_machine = StateMachine()
        return client

    @pytest.mark.asyncio
    async def test_vphone_status_disconnected(self, mock_client: BridgeClient) -> None:
        """Test vphone_status returns correct state when disconnected."""
        from vphone_mcp.server import vphone_status

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            result = await vphone_status()

            assert not result.connected
            assert result.state == ConnectionState.DISCONNECTED

    @pytest.mark.asyncio
    async def test_vphone_status_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_status returns correct state when connected."""
        from vphone_mcp.server import vphone_status

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            result = await vphone_status()

            assert result.connected
            assert result.state == ConnectionState.CONNECTED

    @pytest.mark.asyncio
    async def test_vphone_connect_already_connected(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_connect when already connected."""
        from vphone_mcp.server import vphone_connect

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        mock_client._version = 1
        mock_client._features = [Feature.HID]

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            result = await vphone_connect()

            assert result.status == ConnectionState.CONNECTED
            assert result.version == "1"

    @pytest.mark.asyncio
    async def test_vphone_disconnect(self, mock_client: BridgeClient) -> None:
        """Test vphone_disconnect."""
        from vphone_mcp.server import vphone_disconnect

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            result = await vphone_disconnect()

            assert not result.connected
            assert result.state == ConnectionState.DISCONNECTED

    @pytest.mark.asyncio
    async def test_vphone_ping_not_connected(self, mock_client: BridgeClient) -> None:
        """Test vphone_ping raises error when not connected."""
        from vphone_mcp.server import vphone_ping

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_ping()

    @pytest.mark.asyncio
    async def test_vphone_ping_reconnecting(self, mock_client: BridgeClient) -> None:
        """Test vphone_ping raises error when reconnecting."""
        from vphone_mcp.server import vphone_ping

        await mock_client._state_machine.transition(ConnectionState.CONNECTING)
        await mock_client._state_machine.transition(ConnectionState.CONNECTED)
        await mock_client._state_machine.transition(ConnectionState.RECONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(ConnectionUnavailableError):
                await vphone_ping()

    @pytest.mark.asyncio
    async def test_vphone_version_not_connected(
        self, mock_client: BridgeClient
    ) -> None:
        """Test vphone_version raises error when not connected."""
        from vphone_mcp.server import vphone_version

        with patch("vphone_mcp.server._get_client", return_value=mock_client):
            with pytest.raises(NotConnectedError):
                await vphone_version()


class TestConnectionLostHandling:
    """Tests for connection lost handling."""

    @pytest.mark.asyncio
    async def test_cancel_pending_requests(self) -> None:
        """Test that pending requests are cancelled on connection loss."""
        client = BridgeClient()

        future = asyncio.get_event_loop().create_future()
        client._pending["test-id"] = future

        await client._cancel_pending_requests(ConnectionLostError("Test"))

        assert future.done()
        assert future.exception() is not None

    @pytest.mark.asyncio
    async def test_receive_loop_sets_error_state(self) -> None:
        """Test that receive loop sets error state on exception."""
        client = BridgeClient()

        mock_reader = AsyncMock()
        mock_reader.read.side_effect = ConnectionLostError("Connection lost")
        client._reader = mock_reader

        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        await client._receive_loop()

        assert client.state == ConnectionState.ERROR

    @pytest.mark.asyncio
    async def test_connected_to_error_transition(self) -> None:
        """Test that CONNECTED can transition to ERROR."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.CONNECTED)
        await sm.transition(ConnectionState.ERROR)

        assert sm.state == ConnectionState.ERROR


class TestReconnection:
    """Tests for reconnection logic."""

    @pytest.mark.asyncio
    async def test_reconnect_transitions_state(self) -> None:
        """Test that reconnect transitions through RECONNECTING state."""
        client = BridgeClient(socket_path="/nonexistent/socket")

        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        with pytest.raises(ConnectionError):
            await client.reconnect()

    @pytest.mark.asyncio
    async def test_reconnect_max_retries(self) -> None:
        """Test that reconnect respects max retries."""
        client = BridgeClient(socket_path="/nonexistent/socket")

        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        with pytest.raises(ConnectionError, match="failed after"):
            await client.reconnect()


class TestProtocol:
    """Tests for protocol message handling."""

    def test_hello_request_with_auth(self) -> None:
        """Test that HelloRequest can include auth."""
        from vphone_mcp.bridge.protocol import HelloRequest, encode_hello

        request = HelloRequest(auth="Bearer test-token")

        encoded = encode_hello(request)

        assert encoded["v"] == 1
        assert encoded["t"] == "hello"
        assert encoded["auth"] == "Bearer test-token"

    def test_hello_request_without_auth(self) -> None:
        """Test that HelloRequest works without auth."""
        from vphone_mcp.bridge.protocol import HelloRequest, encode_hello

        request = HelloRequest()

        encoded = encode_hello(request)

        assert encoded["v"] == 1
        assert encoded["t"] == "hello"
        assert "auth" not in encoded

    def test_decode_hello_response(self) -> None:
        """Test decoding hello response."""
        from vphone_mcp.bridge.protocol import decode_hello_response

        data = {
            "v": 1,
            "t": "ok",
            "name": "vphoned",
            "features": ["hid", "location"],
        }

        response = decode_hello_response(data)

        assert response.version == 1
        assert response.name == "vphoned"
        assert Feature.HID in response.features
        assert Feature.LOCATION in response.features


class TestStateTransitions:
    """Tests for all valid state transitions."""

    @pytest.mark.asyncio
    async def test_disconnected_to_connecting(self) -> None:
        """Test DISCONNECTED → CONNECTING transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)

        assert sm.state == ConnectionState.CONNECTING

    @pytest.mark.asyncio
    async def test_connecting_to_connected(self) -> None:
        """Test CONNECTING → CONNECTED transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.CONNECTED)

        assert sm.state == ConnectionState.CONNECTED

    @pytest.mark.asyncio
    async def test_connecting_to_error(self) -> None:
        """Test CONNECTING → ERROR transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.ERROR)

        assert sm.state == ConnectionState.ERROR

    @pytest.mark.asyncio
    async def test_connected_to_reconnecting(self) -> None:
        """Test CONNECTED → RECONNECTING transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.CONNECTED)
        await sm.transition(ConnectionState.RECONNECTING)

        assert sm.state == ConnectionState.RECONNECTING

    @pytest.mark.asyncio
    async def test_connected_to_disconnected(self) -> None:
        """Test CONNECTED → DISCONNECTED transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.CONNECTED)
        await sm.transition(ConnectionState.DISCONNECTED)

        assert sm.state == ConnectionState.DISCONNECTED

    @pytest.mark.asyncio
    async def test_reconnecting_to_connected(self) -> None:
        """Test RECONNECTING → CONNECTED transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.CONNECTED)
        await sm.transition(ConnectionState.RECONNECTING)
        await sm.transition(ConnectionState.CONNECTED)

        assert sm.state == ConnectionState.CONNECTED

    @pytest.mark.asyncio
    async def test_reconnecting_to_error(self) -> None:
        """Test RECONNECTING → ERROR transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.CONNECTED)
        await sm.transition(ConnectionState.RECONNECTING)
        await sm.transition(ConnectionState.ERROR)

        assert sm.state == ConnectionState.ERROR

    @pytest.mark.asyncio
    async def test_error_to_connecting(self) -> None:
        """Test ERROR → CONNECTING transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.ERROR)
        await sm.transition(ConnectionState.CONNECTING)

        assert sm.state == ConnectionState.CONNECTING

    @pytest.mark.asyncio
    async def test_error_to_disconnected(self) -> None:
        """Test ERROR → DISCONNECTED transition."""
        sm = StateMachine()

        await sm.transition(ConnectionState.CONNECTING)
        await sm.transition(ConnectionState.ERROR)
        await sm.transition(ConnectionState.DISCONNECTED)

        assert sm.state == ConnectionState.DISCONNECTED


class TestClientConnectionTimeout:
    """Tests for connection timeout handling."""

    @pytest.mark.asyncio
    async def test_connect_socket_timeout(self) -> None:
        """Test that socket connection timeout raises ConnectionTimeoutError."""
        from pathlib import Path

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)

        from vphone_mcp.errors.exceptions import ConnectionTimeoutError

        with patch.object(Path, "exists", return_value=True):
            with patch("asyncio.open_unix_connection") as mock_connect:
                mock_connect.side_effect = asyncio.TimeoutError()
                with pytest.raises(ConnectionTimeoutError, match="timed out"):
                    await client._connect_socket()

    @pytest.mark.asyncio
    async def test_connect_socket_os_error(self) -> None:
        """Test that socket OSError raises ConnectionError."""
        from pathlib import Path

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)

        with patch.object(Path, "exists", return_value=True):
            with patch("asyncio.open_unix_connection") as mock_connect:
                mock_connect.side_effect = OSError("Connection refused")
                with pytest.raises(ConnectionError, match="Failed to connect"):
                    await client._connect_socket()


class TestHandshakeErrors:
    """Tests for handshake error handling."""

    @pytest.mark.asyncio
    async def test_handshake_no_response(self) -> None:
        """Test handshake with no response raises HandshakeError."""
        client = BridgeClient()
        client._writer = AsyncMock()
        client._reader = AsyncMock()
        client._reader.read.return_value = b""

        from vphone_mcp.errors.exceptions import HandshakeError

        with pytest.raises(HandshakeError, match="No response"):
            await client._handshake()

    @pytest.mark.asyncio
    async def test_handshake_incomplete_response(self) -> None:
        """Test handshake with incomplete response raises HandshakeError."""
        client = BridgeClient()
        client._writer = AsyncMock()
        client._reader = AsyncMock()
        client._reader.read.return_value = b"\x00\x00\x00\x05X"

        from vphone_mcp.errors.exceptions import HandshakeError

        with pytest.raises(HandshakeError, match="Incomplete"):
            await client._handshake()


class TestClientCleanup:
    """Tests for client cleanup paths."""

    @pytest.mark.asyncio
    async def test_cleanup_with_receive_task(self) -> None:
        """Test cleanup cancels receive task."""
        client = BridgeClient()

        async def mock_coro() -> None:
            pass

        mock_task = asyncio.create_task(mock_coro())
        client._receive_task = mock_task

        await client._cleanup()

        assert mock_task.cancelled() or client._receive_task is None

    @pytest.mark.asyncio
    async def test_cleanup_with_writer(self) -> None:
        """Test cleanup closes writer."""
        client = BridgeClient()

        mock_writer = AsyncMock()
        client._writer = mock_writer

        await client._cleanup()

        mock_writer.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_cleanup_writer_exception(self) -> None:
        """Test cleanup handles writer close exception."""
        client = BridgeClient()

        mock_writer = AsyncMock()
        mock_writer.close.side_effect = Exception("Close error")
        client._writer = mock_writer

        await client._cleanup()

        assert client._writer is None


class TestRequestTimeout:
    """Tests for request timeout handling."""

    @pytest.mark.asyncio
    async def test_request_timeout_raises_error(self) -> None:
        """Test that request timeout raises RequestTimeoutError."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_writer = AsyncMock()
        client._writer = mock_writer

        from vphone_mcp.errors.exceptions import RequestTimeoutError

        with pytest.raises(RequestTimeoutError, match="timed out"):
            await client.request(MessageType.PING, {}, timeout=0.001)

    @pytest.mark.asyncio
    async def test_request_exception_removes_pending(self) -> None:
        """Test that request exception removes pending request."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_writer = AsyncMock()
        mock_writer.drain.side_effect = Exception("Write error")
        client._writer = mock_writer

        with pytest.raises(Exception, match="Write error"):
            await client.request(MessageType.PING, {}, request_id="test-id")

        assert "test-id" not in client._pending


class TestReceiveLoop:
    """Tests for receive loop handling."""

    @pytest.mark.asyncio
    async def test_receive_loop_handles_response(self) -> None:
        """Test receive loop dispatches response to pending future."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        from vphone_mcp.bridge.framing import FrameEncoder
        from vphone_mcp.bridge.protocol import BridgeResponse

        response = BridgeResponse(id="test-id", type="ok", payload={})
        frame = FrameEncoder.encode_json(response.model_dump())

        mock_reader = AsyncMock()
        mock_reader.read.side_effect = [frame, b""]
        client._reader = mock_reader

        future: asyncio.Future[BridgeResponse] = (
            asyncio.get_event_loop().create_future()
        )
        client._pending["test-id"] = future

        await client._receive_loop()

        assert future.done()
        assert future.result().id == "test-id"

    @pytest.mark.asyncio
    async def test_receive_loop_cancelled(self) -> None:
        """Test receive loop handles cancellation."""
        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_reader = AsyncMock()
        mock_reader.read.side_effect = asyncio.CancelledError()
        client._reader = mock_reader

        await client._receive_loop()

        assert client.state == ConnectionState.CONNECTED


class TestClientContextManager:
    """Tests for async context manager."""

    @pytest.mark.asyncio
    async def test_context_manager_enter(self) -> None:
        """Test context manager enter connects."""
        client = BridgeClient()

        with patch.object(client, "connect", new_callable=AsyncMock) as mock_connect:
            mock_connect.return_value = HelloResponse(version=1, features=[])

            result = await client.__aenter__()

            assert result is client
            mock_connect.assert_called_once()

    @pytest.mark.asyncio
    async def test_context_manager_exit(self) -> None:
        """Test context manager exit disconnects."""
        client = BridgeClient()

        with patch.object(
            client, "disconnect", new_callable=AsyncMock
        ) as mock_disconnect:
            await client.__aexit__(None, None, None)

            mock_disconnect.assert_called_once()


class TestStateMachineMethods:
    """Tests for StateMachine helper methods."""

    def test_is_connecting(self) -> None:
        """Test is_connecting check."""
        sm = StateMachine()

        assert not sm.is_connecting()

        sm._state = ConnectionState.CONNECTING
        assert sm.is_connecting()

    def test_is_error(self) -> None:
        """Test is_error check."""
        sm = StateMachine()

        assert not sm.is_error()

        sm._state = ConnectionState.ERROR
        assert sm.is_error()

    @pytest.mark.asyncio
    async def test_listener_exception_handled(self) -> None:
        """Test that listener exceptions are caught."""
        sm = StateMachine()

        def bad_listener(old: ConnectionState, new: ConnectionState) -> None:
            raise ValueError("Listener error")

        sm.add_listener(bad_listener)

        await sm.transition(ConnectionState.CONNECTING)

        assert sm.state == ConnectionState.CONNECTING


class TestServerEnsureConnected:
    """Tests for server _ensure_connected function."""

    @pytest.mark.asyncio
    async def test_ensure_connected_error_state(self) -> None:
        """Test _ensure_connected raises error in ERROR state."""
        from vphone_mcp.server import _ensure_connected

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.set_error(ConnectionError("Test error"))

        with patch("vphone_mcp.server._get_client", return_value=client):
            with pytest.raises(ConnectionError, match="error state"):
                await _ensure_connected()

    @pytest.mark.asyncio
    async def test_ensure_connected_connecting_state(self) -> None:
        """Test _ensure_connected raises error in CONNECTING state."""
        from vphone_mcp.server import _ensure_connected

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)

        with patch("vphone_mcp.server._get_client", return_value=client):
            with pytest.raises(ConnectionUnavailableError, match="in progress"):
                await _ensure_connected()

    @pytest.mark.asyncio
    async def test_ensure_connected_auto_connect(self) -> None:
        """Test _ensure_connected auto-connects when connected property is False."""
        from vphone_mcp.server import _ensure_connected

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)
        client._version = 1
        client._features = []

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "connect", new_callable=AsyncMock
            ) as mock_connect:
                mock_connect.return_value = HelloResponse(version=1, features=[])
                with patch.object(type(client), "connected", False):
                    await _ensure_connected()
                    mock_connect.assert_called_once()


class TestServerGetClient:
    """Tests for server _get_client function."""

    def test_get_client_creates_singleton(self) -> None:
        """Test _get_client creates client singleton."""
        from vphone_mcp.server import _get_client
        import vphone_mcp.server as server_module

        server_module._client = None

        client1 = _get_client()
        client2 = _get_client()

        assert client1 is client2

        server_module._client = None


class TestServerConnect:
    """Tests for server vphone_connect function."""

    @pytest.mark.asyncio
    async def test_vphone_connect_new_connection(self) -> None:
        """Test vphone_connect creates new connection."""
        from vphone_mcp.server import vphone_connect

        client = BridgeClient()

        async def mock_connect_impl() -> HelloResponse:
            await client._state_machine.transition(ConnectionState.CONNECTING)
            await client._state_machine.transition(ConnectionState.CONNECTED)
            client._version = 2
            client._features = [Feature.HID]
            return HelloResponse(version=2, features=[Feature.HID])

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "connect", new_callable=AsyncMock
            ) as mock_connect:
                mock_connect.side_effect = mock_connect_impl

                result = await vphone_connect()

                assert result.status == ConnectionState.CONNECTED
                mock_connect.assert_called_once()


class TestServerPing:
    """Tests for server vphone_ping function."""

    @pytest.mark.asyncio
    async def test_vphone_ping_success(self) -> None:
        """Test vphone_ping returns latency."""
        from vphone_mcp.server import vphone_ping

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_ping()

                assert result.latency_ms >= 0
                mock_request.assert_called_once()


class TestServerVersion:
    """Tests for server vphone_version function."""

    @pytest.mark.asyncio
    async def test_vphone_version_success(self) -> None:
        """Test vphone_version returns version info."""
        from vphone_mcp.server import vphone_version

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {
            "version": "1.0.0",
            "protocol_version": 2,
            "features": ["hid"],
        }

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_version()

                assert result.version == "1.0.0"
                assert result.protocol_version == 2
                mock_request.assert_called_once()


class TestServerHidTools:
    """Tests for server HID tools."""

    @pytest.mark.asyncio
    async def test_vphone_hid_press_success(self) -> None:
        """Test vphone_hid_press sends correct message."""
        from vphone_mcp.server import vphone_hid_press

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_hid_press(page=1, usage=2)

                assert result.success
                call_args = mock_request.call_args
                assert call_args[0][0] == MessageType.HID
                assert call_args[0][1]["page"] == 1
                assert call_args[0][1]["usage"] == 2

    @pytest.mark.asyncio
    async def test_vphone_home_success(self) -> None:
        """Test vphone_home sends correct message."""
        from vphone_mcp.server import vphone_home

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_home()

                assert result.success
                mock_request.assert_called_once()

    @pytest.mark.asyncio
    async def test_vphone_power_success(self) -> None:
        """Test vphone_power sends correct message."""
        from vphone_mcp.server import vphone_power

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_power()

                assert result.success
                mock_request.assert_called_once()

    @pytest.mark.asyncio
    async def test_vphone_volume_up_success(self) -> None:
        """Test vphone_volume_up sends correct message."""
        from vphone_mcp.server import vphone_volume_up

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_volume_up()

                assert result.success
                mock_request.assert_called_once()

    @pytest.mark.asyncio
    async def test_vphone_volume_down_success(self) -> None:
        """Test vphone_volume_down sends correct message."""
        from vphone_mcp.server import vphone_volume_down

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_volume_down()

                assert result.success
                mock_request.assert_called_once()


class TestServerLocationTools:
    """Tests for server location tools."""

    @pytest.mark.asyncio
    async def test_vphone_set_location_success(self) -> None:
        """Test vphone_set_location sends correct message."""
        from vphone_mcp.server import vphone_set_location

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_set_location(latitude=45.0, longitude=-75.0)

                assert result.success
                assert result.latitude == 45.0
                assert result.longitude == -75.0
                call_args = mock_request.call_args
                assert call_args[0][0] == MessageType.LOCATION

    @pytest.mark.asyncio
    async def test_vphone_stop_location_success(self) -> None:
        """Test vphone_stop_location sends correct message."""
        from vphone_mcp.server import vphone_stop_location

        client = BridgeClient()
        await client._state_machine.transition(ConnectionState.CONNECTING)
        await client._state_machine.transition(ConnectionState.CONNECTED)

        mock_response = MagicMock()
        mock_response.payload = {"success": True}

        with patch("vphone_mcp.server._get_client", return_value=client):
            with patch.object(
                client, "request", new_callable=AsyncMock
            ) as mock_request:
                mock_request.return_value = mock_response

                result = await vphone_stop_location()

                assert result.success
                call_args = mock_request.call_args
                assert call_args[0][0] == MessageType.LOCATION_STOP


class TestServerMain:
    """Tests for server main function."""

    def test_main_exists(self) -> None:
        """Test main function exists and is callable."""
        from vphone_mcp.server import main

        assert callable(main)
