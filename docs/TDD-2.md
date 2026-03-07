## 2. Architecture Decision

### 2.1 Selected Architecture: Unix Domain Socket Bridge

**Description**: Extend vphone-cli to expose the control channel via a Unix domain socket, enabling Python to connect without TCP or direct vsock access.

**Rationale**:

1. **Simplicity**: Python's `socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)` is mature and well-documented
2. **Security**: UDS uses filesystem permissions, no network exposure
3. **Maintainability**: Clean protocol boundary between Swift and Python
4. **Performance**: Zero network overhead, direct kernel buffer passing
5. **Compatibility**: Works with existing vphone-cli architecture

### 2.2 Architecture Diagram

```mermaid
flowchart TB
    subgraph Host[macOS Host]
        subgraph MCP[MCP Server - Python]
            FastMCP[FastMCP Tools]
            BridgeClient[Bridge Client]
        end
        
        subgraph VPhone[vphone-cli - Swift]
            UDSListener[UDS Listener]
            VPhoneControl[VPhoneControl]
        end
        
        subgraph VZ[Virtualization.framework]
            VZVirtioSocketDevice[VZVirtioSocketDevice]
        end
    end
    
    subgraph Guest[iOS Guest VM]
        vphoned[vphoned daemon]
    end
    
    FastMCP --> BridgeClient
    BridgeClient --> |Unix Domain Socket| UDSListener
    UDSListener --> VPhoneControl
    VPhoneControl --> |vsock port 1337| VZVirtioSocketDevice
    VZVirtioSocketDevice --> |VirtIO| vphoned
```

### 2.3 Bridge Socket Location

| Parameter | Value |
|-----------|-------|
| Socket Path | `~/.vphone/bridge.sock` |
| Permissions | 0600 (owner read/write only) |
| Backlog | 5 connections |
