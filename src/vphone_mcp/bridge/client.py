"""
Multiplexed UDS client for vphone bridge communication.
Handles connection management, request multiplexing, and recovery.
"""

import asyncio
import os
import uuid
from pathlib import Path
from typing import Any

from vphone_mcp.models.enums import (
    ConnectionState,
    MessageType,
    BRIDGE_SOCKET_PATH,
    CONNECT_TIMEOUT_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
    RECONNECT_INITIAL_DELAY_SECONDS,
    RECONNECT_MAX_DELAY_SECONDS,
    RECONNECT_MULTIPLIER,
    RECONNECT_MAX_RETRIES,
    Feature,
)
from vphone_mcp.bridge.protocol import (
    BridgeRequest,
    BridgeResponse,
    HelloRequest,
    HelloResponse,
    is_hello_message,
    decode_hello_response,
    encode_hello,
)
from vphone_mcp.bridge.framing import FrameEncoder, FrameDecoder
from vphone_mcp.state.machine import StateMachine
from vphone_mcp.errors.exceptions import (
    ConnectionError,
    NotConnectedError,
    ConnectionTimeoutError,
    ConnectionLostError,
    ConnectionUnavailableError,
    RequestTimeoutError,
    HandshakeError,
)


VPHONE_API_TOKEN_ENV = "VPHONE_API_TOKEN"


class BridgeClient:
    """
    Async multiplexed client for vphone bridge.

    Features:
    - Request multiplexing with unique IDs
    - Connection state management via StateMachine
    - Automatic reconnection with exponential backoff
    - Streaming response support
    """

    def __init__(
        self,
        socket_path: str | Path | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        reconnect: bool = True,
    ) -> None:
        self._socket_path = Path(socket_path or BRIDGE_SOCKET_PATH).expanduser()
        self._timeout = timeout
        self._reconnect_enabled = reconnect

        self._state_machine = StateMachine()
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

        self._pending: dict[str, asyncio.Future[BridgeResponse]] = {}
        self._decoder = FrameDecoder()
        self._receive_task: asyncio.Task[None] | None = None

        self._lock = asyncio.Lock()
        self._features: list[Feature] = []
        self._version: int = 0

    @property
    def state(self) -> ConnectionState:
        return self._state_machine.state

    @property
    def connected(self) -> bool:
        return self._state_machine.is_connected()

    @property
    def features(self) -> list[Feature]:
        return self._features.copy()

    def _get_auth_token(self) -> str | None:
        """Get authentication token from environment variable."""
        return os.environ.get(VPHONE_API_TOKEN_ENV)

    def _validate_state_for_request(self) -> None:
        """
        Validate that the client is in a valid state for making requests.

        Raises:
            ConnectionUnavailableError: If in RECONNECTING state
            NotConnectedError: If in DISCONNECTED state
        """
        current_state = self._state_machine.state

        if current_state == ConnectionState.RECONNECTING:
            raise ConnectionUnavailableError("Bridge is reconnecting, try again later")

        if current_state == ConnectionState.DISCONNECTED:
            raise NotConnectedError("Not connected to bridge")

        if current_state == ConnectionState.ERROR:
            raise ConnectionError(
                f"Connection in error state: {self._state_machine.last_error}"
            )

        if current_state == ConnectionState.CONNECTING:
            raise ConnectionUnavailableError("Connection in progress, try again later")

    async def connect(self) -> HelloResponse:
        """
        Connect to the bridge and perform handshake.

        Raises:
            ConnectionError: If connection fails
            HandshakeError: If handshake fails
        """
        async with self._lock:
            if self._state_machine.is_connected():
                return HelloResponse(version=self._version, features=self._features)

            await self._state_machine.transition(ConnectionState.CONNECTING)

            try:
                await self._connect_socket()
                response = await self._handshake()
                await self._state_machine.transition(ConnectionState.CONNECTED)
                self._receive_task = asyncio.create_task(self._receive_loop())
                return response
            except Exception as e:
                await self._state_machine.set_error(e)
                await self._cleanup()
                raise

    async def _connect_socket(self) -> None:
        """Connect to the Unix Domain Socket."""
        if not self._socket_path.exists():
            raise ConnectionError(f"Bridge socket not found: {self._socket_path}")

        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_unix_connection(str(self._socket_path)),
                timeout=CONNECT_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            raise ConnectionTimeoutError(f"Connection timed out: {self._socket_path}")
        except OSError as e:
            raise ConnectionError(f"Failed to connect: {e}")

    async def _handshake(self) -> HelloResponse:
        """Perform hello handshake with the bridge."""
        auth_token = self._get_auth_token()
        request = HelloRequest(auth=f"Bearer {auth_token}" if auth_token else None)
        frame = FrameEncoder.encode_json(encode_hello(request))

        self._writer.write(frame)
        await self._writer.drain()

        response_frame = await asyncio.wait_for(
            self._reader.read(65536),
            timeout=CONNECT_TIMEOUT_SECONDS,
        )

        if not response_frame:
            raise HandshakeError("No response received during handshake")

        decoder = FrameDecoder()
        decoder.feed(response_frame)
        result = decoder.decode()

        if result is None:
            raise HandshakeError("Incomplete handshake response")

        response_data, _ = result
        response = decode_hello_response(response_data)

        self._version = response.version
        self._features = list(response.features)

        return response

    async def disconnect(self) -> None:
        """Disconnect from the bridge."""
        async with self._lock:
            await self._cancel_pending_requests(
                ConnectionLostError("Connection closed by client")
            )
            await self._cleanup()
            self._state_machine.reset()

    async def _cancel_pending_requests(self, error: Exception) -> None:
        """Cancel all pending requests with the given error."""
        for request_id, future in list(self._pending.items()):
            if not future.done():
                future.set_exception(error)
        self._pending.clear()

    async def _cleanup(self) -> None:
        """Clean up connection resources."""
        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass
            self._receive_task = None

        if self._writer:
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except Exception:
                pass
            self._writer = None

        self._reader = None
        self._decoder.reset()

    async def request(
        self,
        message_type: MessageType,
        payload: dict[str, Any] | None = None,
        timeout: float | None = None,
        request_id: str | None = None,
    ) -> BridgeResponse:
        """
        Send a request and wait for the response.

        Args:
            message_type: Type of message to send
            payload: Message payload
            timeout: Optional timeout override
            request_id: Optional request ID (auto-generated if not provided)

        Returns:
            BridgeResponse from the server

        Raises:
            NotConnectedError: If not connected
            ConnectionUnavailableError: If reconnecting
            RequestTimeoutError: If request times out
        """
        self._validate_state_for_request()

        payload = payload or {}

        if is_hello_message({"type": message_type.value}):
            request_id = None
        else:
            request_id = request_id or self._generate_id()

        request = BridgeRequest(type=message_type, id=request_id, payload=payload)
        future: asyncio.Future[BridgeResponse] = (
            asyncio.get_event_loop().create_future()
        )

        if request_id:
            self._pending[request_id] = future

        try:
            frame = FrameEncoder.encode_json(request.model_dump())
            self._writer.write(frame)
            await self._writer.drain()

            return await asyncio.wait_for(
                future,
                timeout=timeout or self._timeout,
            )
        except asyncio.TimeoutError:
            if request_id:
                self._pending.pop(request_id, None)
            raise RequestTimeoutError(f"Request timed out: {message_type}")
        except Exception:
            if request_id:
                self._pending.pop(request_id, None)
            raise

    async def _receive_loop(self) -> None:
        """Background task to receive and dispatch responses."""
        try:
            while self._state_machine.is_connected():
                data = await self._reader.read(65536)
                if not data:
                    raise ConnectionLostError("Connection closed by server")

                self._decoder.feed(data)

                while True:
                    result = self._decoder.decode()
                    if result is None:
                        break

                    response_data, _ = result
                    response = BridgeResponse.model_validate(response_data)

                    if response.id and response.id in self._pending:
                        future = self._pending.pop(response.id)
                        if not future.done():
                            future.set_result(response)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            await self._state_machine.set_error(e)
            await self._cancel_pending_requests(
                ConnectionLostError("Connection lost during request")
            )

    @staticmethod
    def _generate_id() -> str:
        """Generate a unique request ID."""
        return uuid.uuid4().hex[:16]

    async def reconnect(self) -> HelloResponse:
        """
        Attempt to reconnect with exponential backoff.

        Uses backoff: 1s → 2s → 4s → 8s → 16s (max 30s)
        Max retries: 5

        Returns:
            HelloResponse on successful reconnection

        Raises:
            ConnectionError: If all reconnection attempts fail
        """
        delay = RECONNECT_INITIAL_DELAY_SECONDS
        attempts = 0

        while attempts < RECONNECT_MAX_RETRIES:
            attempts += 1

            try:
                await self._cleanup()
                await self._state_machine.transition(ConnectionState.RECONNECTING)
                return await self.connect()
            except Exception:
                if attempts >= RECONNECT_MAX_RETRIES:
                    await self._state_machine.set_error(
                        ConnectionError(
                            f"Reconnection failed after {attempts} attempts"
                        )
                    )
                    raise ConnectionError(
                        f"Reconnection failed after {attempts} attempts"
                    )

                await asyncio.sleep(delay)
                delay = min(delay * RECONNECT_MULTIPLIER, RECONNECT_MAX_DELAY_SECONDS)

        raise ConnectionError("Reconnection failed")

    async def __aenter__(self) -> "BridgeClient":
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        await self.disconnect()
