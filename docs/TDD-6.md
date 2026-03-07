## 6. Python Project Structure

### 6.1 Directory Layout

```
vphone-mcp/
├── pyproject.toml           # Project configuration (uv)
├── README.md                # Project documentation
├── LICENSE                  # MIT License
├── .python-version          # Python version (3.13)
├── .gitignore               # Git ignore rules
├── docs/
│   ├── TDD-0.md             # Document index and history
│   ├── TDD-1.md             # Executive summary
│   ├── TDD-2.md             # Architecture decisions
│   ├── TDD-3.md             # Bridge protocol specification
│   ├── TDD-4.md             # FastMCP tool schema definition
│   ├── TDD-5.md             # Lifecycle management
│   ├── TDD-6.md             # Python project structure (this document)
│   ├── TDD-7.md             # Error handling strategy
│   ├── TDD-8.md             # Security considerations
│   ├── TDD-9.md             # Testing strategy
│   └── TDD-10.md            # Appendices
├── src/
│   └── vphone_mcp/
│       ├── __init__.py      # Package initialization
│       ├── server.py        # FastMCP server entry point
│       ├── bridge/
│       │   ├── __init__.py
│       │   ├── client.py    # Bridge client implementation
│       │   ├── protocol.py  # Protocol constants and helpers
│       │   └── framing.py   # Length-prefixed JSON framing
│       ├── tools/
│       │   ├── __init__.py
│       │   ├── connection.py # Connection management tools
│       │   ├── hid.py        # HID control tools
│       │   ├── location.py   # Location simulation tools
│       │   ├── files.py      # File operation tools
│       │   ├── devmode.py    # Developer mode tools
│       │   └── ipa.py        # IPA installation tools
│       ├── models/
│       │   ├── __init__.py
│       │   ├── enums.py      # Enumeration types
│       │   ├── inputs.py     # Pydantic input models
│       │   └── outputs.py    # Pydantic output models
│       ├── state/
│       │   ├── __init__.py
│       │   ├── machine.py    # Connection state machine
│       │   └── manager.py    # State manager
│       └── errors/
│           ├── __init__.py
│           └── exceptions.py # Custom exception classes
└── tests/
    ├── __init__.py
    ├── conftest.py          # Pytest fixtures
    ├── test_bridge/
    ├── test_tools/
    └── test_state/
```

### 6.2 Module Responsibilities

| Module | Responsibility |
|--------|----------------|
| `server.py` | FastMCP server initialization and lifecycle |
| `bridge/client.py` | Unix domain socket client, request/response handling |
| `bridge/protocol.py` | Protocol constants, message type enums |
| `bridge/framing.py` | Length-prefixed JSON encoding/decoding |
| `tools/*.py` | FastMCP tool implementations |
| `models/*.py` | Pydantic models for type safety |
| `state/machine.py` | Connection state machine implementation |
| `errors/exceptions.py` | Domain-specific exceptions |

### 6.3 Dependency Management

**Dependencies** (managed via `uv`):

| Package | Version | Purpose |
|---------|---------|---------|
| `fastmcp` | ^2.0 | MCP server framework |
| `pydantic` | ^2.0 | Data validation and serialization |
| `structlog` | ^24.0 | Structured logging |

**Development Dependencies**:

| Package | Version | Purpose |
|---------|---------|---------|
| `pytest` | ^8.0 | Testing framework |
| `pytest-asyncio` | ^0.24 | Async test support |
| `mypy` | ^1.0 | Static type checking |
| `ruff` | ^0.8 | Linting and formatting |

### 6.4 Configuration Management

**Configuration Sources** (priority order):

1. Environment variables (highest priority)
2. Configuration file (`~/.vphone/config.toml`)
3. Default values (lowest priority)

**Configuration Parameters**:

| Parameter | Env Var | Default | Description |
|-----------|---------|---------|-------------|
| `bridge_socket_path` | `VPHONE_BRIDGE_SOCKET` | `~/.vphone/bridge.sock` | UDS path |
| `default_timeout` | `VPHONE_DEFAULT_TIMEOUT` | 10 | Default timeout (seconds) |
| `slow_timeout` | `VPHONE_SLOW_TIMEOUT` | 30 | Slow operation timeout |
| `transfer_timeout` | `VPHONE_TRANSFER_TIMEOUT` | 180 | Transfer timeout |
| `reconnect_max_retries` | `VPHONE_RECONNECT_RETRIES` | 5 | Max reconnection attempts |
| `log_level` | `VPHONE_LOG_LEVEL` | `INFO` | Logging level |

### 6.5 Deployment & Operations Model

#### 6.5.1 Process Supervision

The MCP server should be managed by a process supervisor for production deployments:

| Platform | Supervisor | Configuration |
|----------|------------|---------------|
| macOS | launchd | `~/Library/LaunchAgents/com.vphone.mcp.plist` |
| Linux | systemd | `/etc/systemd/user/vphone-mcp.service` |

**launchd Example (macOS)**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.vphone.mcp</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/local/bin/vphone-mcp</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/vphone-mcp.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/vphone-mcp.err</string>
</dict>
</plist>
```

#### 6.5.2 Stale Socket Cleanup

On startup, the server MUST clean up stale socket files:

```python
def cleanup_stale_socket(socket_path: str) -> None:
    """Remove stale socket file if it exists."""
    if os.path.exists(socket_path):
        # Check if it's a socket
        if stat.S_ISSOCK(os.stat(socket_path).st_mode):
            # Try to connect - if fails, socket is stale
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.connect(socket_path)
                sock.close()
                # Socket is active, another instance is running
                raise RuntimeError("Another instance is already running")
            except ConnectionRefusedError:
                # Socket is stale, remove it
                os.unlink(socket_path)
```

#### 6.5.3 Singleton Ownership via File Lock

Prevent multiple instances from running simultaneously:

```python
import fcntl

class SingletonLock:
    """File-based singleton lock."""
    
    def __init__(self, lock_path: str = "~/.vphone/mcp.lock"):
        self.lock_path = os.path.expanduser(lock_path)
        self.lock_file = None
    
    def acquire(self) -> bool:
        """Acquire singleton lock. Returns False if already locked."""
        self.lock_file = open(self.lock_path, "w")
        try:
            fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            self.lock_file.close()
            return False
    
    def release(self) -> None:
        """Release singleton lock."""
        if self.lock_file:
            fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_UN)
            self.lock_file.close()
            os.unlink(self.lock_path)
```

#### 6.5.4 Token Rotation Procedure

API tokens should be rotated periodically for security:

**Rotation Steps**:

1. Generate new token: `openssl rand -hex 32`
2. Update `VPHONE_API_TOKEN` environment variable
3. Restart MCP server: `launchctl stop com.vphone.mcp && launchctl start com.vphone.mcp`
4. Verify new token works
5. Invalidate old token (if stored elsewhere)

**Rotation Schedule**:

| Environment | Rotation Frequency |
|-------------|-------------------|
| Development | 90 days |
| Production | 30 days |
| High-security | 7 days |
