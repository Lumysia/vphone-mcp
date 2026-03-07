#!/usr/bin/env python3
"""
VPhone MCP Environment Sanity Check Script.

Verifies environment variables and bridge socket connectivity.
Run via: uv run python scripts/sanity_check.py
"""

import asyncio
import os
import sys
from pathlib import Path

from vphone_mcp.bridge.client import BridgeClient
from vphone_mcp.models.enums import BRIDGE_SOCKET_PATH


VPHONE_API_TOKEN = "VPHONE_API_TOKEN"
VPHONE_BRIDGE_SOCKET = "VPHONE_BRIDGE_SOCKET"
VPHONE_LOG_LEVEL = "VPHONE_LOG_LEVEL"

REQUIRED_ENV_VARS = [VPHONE_API_TOKEN]
OPTIONAL_ENV_VARS = [VPHONE_BRIDGE_SOCKET, VPHONE_LOG_LEVEL]
VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR"}


def check_environment_variables() -> dict[str, tuple[bool, str | None]]:
    """Check all environment variables and return their status."""
    results: dict[str, tuple[bool, str | None]] = {}

    for var in REQUIRED_ENV_VARS:
        value = os.environ.get(var)
        if value:
            results[var] = (True, f"set ({len(value)} chars)")
        else:
            results[var] = (False, "NOT SET - required")

    for var in OPTIONAL_ENV_VARS:
        value = os.environ.get(var)
        if value:
            if var == VPHONE_LOG_LEVEL:
                if value.upper() in VALID_LOG_LEVELS:
                    results[var] = (True, f"set to '{value.upper()}'")
                else:
                    results[var] = (False, f"invalid value '{value}' (valid: {', '.join(VALID_LOG_LEVELS)})")
            elif var == VPHONE_BRIDGE_SOCKET:
                results[var] = (True, f"set to '{value}'")
            else:
                results[var] = (True, f"set to '{value}'")
        else:
            default_value = get_default_value(var)
            results[var] = (True, f"not set (using default: {default_value})")

    return results


def get_default_value(var: str) -> str:
    """Get default value for an environment variable."""
    if var == VPHONE_BRIDGE_SOCKET:
        return str(BRIDGE_SOCKET_PATH)
    return "none"


def get_socket_path() -> Path:
    """Get the bridge socket path from environment or default."""
    socket_env = os.environ.get(VPHONE_BRIDGE_SOCKET)
    if socket_env:
        return Path(socket_env).expanduser()
    return Path(BRIDGE_SOCKET_PATH).expanduser()


async def check_bridge_connection() -> tuple[bool, str]:
    """Attempt to connect to the bridge socket and return status."""
    socket_path = get_socket_path()

    if not socket_path.exists():
        return False, f"Socket not found: {socket_path}"

    client = BridgeClient(socket_path=socket_path)

    try:
        hello_response = await client.connect()
        features = ", ".join(f.value for f in hello_response.features) or "none"
        version = hello_response.version
        await client.disconnect()
        return True, f"Connected (version={version}, features=[{features}])"
    except Exception as e:
        return False, f"Connection failed: {e}"


def print_header(title: str) -> None:
    """Print a section header."""
    print(f"\n{'=' * 60}")
    print(f" {title}")
    print(f"{'=' * 60}")


def print_status(name: str, success: bool, message: str) -> None:
    """Print a status line with checkmark or cross."""
    status = "✓" if success else "✗"
    print(f"  {status} {name}: {message}")


async def main() -> int:
    """Run all sanity checks and return exit code."""
    exit_code = 0

    print_header("VPhone MCP Environment Sanity Check")

    print_header("Environment Variables")
    env_results = check_environment_variables()
    for var, (success, message) in env_results.items():
        print_status(var, success, message)
        if not success and var in REQUIRED_ENV_VARS:
            exit_code = 1

    print_header("Bridge Socket Connection")
    socket_path = get_socket_path()
    print(f"  Socket path: {socket_path}")

    connected, message = await check_bridge_connection()
    print_status("Connection", connected, message)
    if not connected:
        exit_code = 1

    print_header("Summary")
    if exit_code == 0:
        print("  ✓ All checks passed")
    else:
        print("  ✗ Some checks failed")

    print()
    return exit_code


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))