"""
Connection state machine for vphone bridge lifecycle management.

Implements state transitions, recovery logic, and event handling for
the bridge client connection lifecycle.
"""

import asyncio
from typing import Callable

from vphone_mcp.models.enums import ConnectionState
from vphone_mcp.errors.exceptions import ProtocolError


class StateMachine:
    """
    Manages connection state transitions with validation.

    Valid transitions:
    - DISCONNECTED → CONNECTING (connect initiated)
    - CONNECTING → CONNECTED (handshake complete)
    - CONNECTING → ERROR (connection failed)
    - CONNECTED → RECONNECTING (connection lost, attempting recovery)
    - RECONNECTING → CONNECTED (recovery successful)
    - RECONNECTING → ERROR (recovery failed)
    - ERROR → CONNECTING (retry)
    - * → DISCONNECTED (disconnect)
    """

    VALID_TRANSITIONS: dict[ConnectionState, set[ConnectionState]] = {
        ConnectionState.DISCONNECTED: {ConnectionState.CONNECTING},
        ConnectionState.CONNECTING: {ConnectionState.CONNECTED, ConnectionState.ERROR},
        ConnectionState.CONNECTED: {
            ConnectionState.RECONNECTING,
            ConnectionState.ERROR,
            ConnectionState.DISCONNECTED,
        },
        ConnectionState.RECONNECTING: {
            ConnectionState.CONNECTED,
            ConnectionState.ERROR,
            ConnectionState.DISCONNECTED,
        },
        ConnectionState.ERROR: {
            ConnectionState.CONNECTING,
            ConnectionState.DISCONNECTED,
        },
    }

    def __init__(
        self, initial_state: ConnectionState = ConnectionState.DISCONNECTED
    ) -> None:
        self._state = initial_state
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[ConnectionState, ConnectionState], None]] = []
        self._recovery_attempts = 0
        self._last_error: Exception | None = None

    @property
    def state(self) -> ConnectionState:
        """Current state of the connection."""
        return self._state

    @property
    def recovery_attempts(self) -> int:
        """Number of recovery attempts made."""
        return self._recovery_attempts

    @property
    def last_error(self) -> Exception | None:
        """Last error that occurred, if any."""
        return self._last_error

    def can_transition_to(self, target: ConnectionState) -> bool:
        """Check if transition to target state is valid."""
        return target in self.VALID_TRANSITIONS.get(self._state, set())

    async def transition(self, target: ConnectionState) -> None:
        """
        Transition to a new state.

        Raises:
            ProtocolError: If transition is not valid
        """
        async with self._lock:
            if not self.can_transition_to(target):
                raise ProtocolError(
                    f"Invalid state transition: {self._state.value} → {target.value}"
                )

            old_state = self._state
            self._state = target

            if target == ConnectionState.CONNECTED:
                self._recovery_attempts = 0
                self._last_error = None
            elif target == ConnectionState.ERROR:
                self._recovery_attempts += 1

            self._notify_listeners(old_state, target)

    def add_listener(
        self, callback: Callable[[ConnectionState, ConnectionState], None]
    ) -> None:
        """Add a state change listener."""
        self._listeners.append(callback)

    def remove_listener(
        self, callback: Callable[[ConnectionState, ConnectionState], None]
    ) -> None:
        """Remove a state change listener."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify_listeners(
        self, old_state: ConnectionState, new_state: ConnectionState
    ) -> None:
        """Notify all listeners of state change."""
        for listener in self._listeners:
            try:
                listener(old_state, new_state)
            except Exception:
                pass

    async def set_error(self, error: Exception) -> None:
        """Set error state with the given exception."""
        self._last_error = error
        await self.transition(ConnectionState.ERROR)

    def reset(self) -> None:
        """Reset state machine to initial state."""
        self._state = ConnectionState.DISCONNECTED
        self._recovery_attempts = 0
        self._last_error = None

    def is_connected(self) -> bool:
        """Check if currently connected."""
        return self._state == ConnectionState.CONNECTED

    def is_connecting(self) -> bool:
        """Check if currently connecting."""
        return self._state == ConnectionState.CONNECTING

    def is_reconnecting(self) -> bool:
        """Check if currently reconnecting."""
        return self._state == ConnectionState.RECONNECTING

    def is_error(self) -> bool:
        """Check if in error state."""
        return self._state == ConnectionState.ERROR

    def is_disconnected(self) -> bool:
        """Check if disconnected."""
        return self._state == ConnectionState.DISCONNECTED
