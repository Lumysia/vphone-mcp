"""
State machine for vPhone MCP.

Manages device connection state, session lifecycle, and state transitions
for the MCP server.
"""

from vphone_mcp.state.machine import StateMachine

__all__ = ["StateMachine"]
