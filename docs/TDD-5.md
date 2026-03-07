## 5. Lifecycle Management

### 5.1 Connection States

#### 5.1.1 Bridge Client Concurrency Model

**Architecture**: Single UDS connection with multiplexed requests.

| Property | Description |
|----------|-------------|
| **Connection Model** | Single UDS connection to bridge |
| **Multiplexing** | All requests share one connection |
| **Request Matching** | Request ID used to match responses |
| **Worker Channels** | None - no internal worker channels |

```mermaid
flowchart LR
    subgraph MCP Server
        R1[Request A]
        R2[Request B]
        R3[Request C]
    end
    
    subgraph Bridge Client
        MUX[Multiplexer]
    end
    
    subgraph Bridge
        CONN[Single UDS Connection]
    end
    
    R1 --> MUX
    R2 --> MUX
    R3 --> MUX
    MUX --> CONN
```

**Request Flow**:
1. Tool calls generate requests with unique IDs
2. All requests sent over single connection
3. Responses may arrive out of order
4. Response matched by ID to waiting caller

### 5.2 Connection State Machine

```mermaid
stateDiagram-v2
    [*] --> Disconnected: Initial
    Disconnected --> Connecting: connect()
    Connecting --> Connected: handshake success
    Connecting --> Error: handshake failed
    Connected --> Disconnected: disconnect()
    Connected --> Reconnecting: connection lost
    Reconnecting --> Connected: reconnect success
    Reconnecting --> Error: max retries exceeded
    Error --> Disconnected: reset()
    Disconnected --> [*]: shutdown
```

### 5.3 State Definitions

| State | Description | Transitions |
|-------|-------------|-------------|
| `DISCONNECTED` | No active connection | → CONNECTING (on connect) |
| `CONNECTING` | Attempting to establish connection | → CONNECTED (success), → ERROR (failure) |
| `CONNECTED` | Active connection with completed handshake | → DISCONNECTED (explicit), → RECONNECTING (lost) |
| `RECONNECTING` | Connection lost, attempting to restore | → CONNECTED (success), → ERROR (max retries) |
| `ERROR` | Unrecoverable error state | → DISCONNECTED (reset) |

### 5.4 Request Handling During Transitions

**When transitioning to RECONNECTING or ERROR state**:

- All pending requests are **CANCELLED** (not queued)
- Return `CONNECTION_LOST` error to all waiting callers
- Callers must retry after reconnection

**When in RECONNECTING state**:

- New requests are **REJECTED** with `CONNECTION_UNAVAILABLE` error
- No queuing (keeps design simple)

**Error Response for Cancelled Requests**:

```json
{
  "v": 1,
  "t": "err",
  "id": "<request_id>",
  "code": "CONNECTION_LOST",
  "msg": "Connection lost during request",
  "details": {
    "request_type": "file_get",
    "state": "RECONNECTING"
  }
}
```

**Error Response for New Requests During Reconnection**:

```json
{
  "v": 1,
  "t": "err",
  "id": "<request_id>",
  "code": "CONNECTION_UNAVAILABLE",
  "msg": "Connection unavailable, currently reconnecting",
  "details": {
    "state": "RECONNECTING",
    "retry_after": 5
  }
}
```

**State Transition Request Handling Table**:

| From State | To State | Pending Requests | New Requests |
|------------|----------|------------------|--------------|
| CONNECTED | RECONNECTING | Cancel with `CONNECTION_LOST` | Reject with `CONNECTION_UNAVAILABLE` |
| CONNECTED | ERROR | Cancel with `CONNECTION_LOST` | Reject with `CONNECTION_UNAVAILABLE` |
| RECONNECTING | CONNECTED | N/A | Accept normally |
| RECONNECTING | ERROR | N/A | Reject with `CONNECTION_UNAVAILABLE` |
| ERROR | DISCONNECTED | N/A | Reject with `NOT_CONNECTED` |

### 5.5 Handshake Sequence

```mermaid
sequenceDiagram
    participant MCP as MCP Server
    participant Bridge as vphone-cli Bridge
    participant Guest as vphoned
    
    MCP->>Bridge: Connect to UDS
    Bridge-->>MCP: Connection accepted
    MCP->>Bridge: hello request
    Bridge->>Guest: hello request (vsock)
    Guest-->>Bridge: hello response (caps)
    Bridge-->>MCP: hello response
    MCP->>MCP: Store capabilities
    MCP->>MCP: Emit on_connect event
```

### 5.6 Reconnection Strategy

**Exponential Backoff Parameters**:

| Parameter | Value |
|-----------|-------|
| Initial Delay | 1 second |
| Maximum Delay | 30 seconds |
| Multiplier | 2.0 |
| Maximum Retries | 5 |
| Jitter | ±10% |

**Backoff Sequence**: 1s → 2s → 4s → 8s → 16s (max 30s)

### 5.7 Graceful Shutdown

**Shutdown Sequence**:

1. Stop accepting new requests
2. Wait for pending requests to complete (up to `shutdown_timeout`)
3. Cancel remaining requests with `CONNECTION_LOST`
4. Close UDS connection
5. Clean up resources

**Configuration**:

| Parameter | Value | Description |
|-----------|-------|-------------|
| `shutdown_timeout` | 10 seconds | Maximum time to wait for pending requests |

### 5.8 Concurrency Control

**Overview**: The MCP server limits concurrent operations to prevent resource exhaustion and ensure predictable performance.

#### 5.6.1 Priority-Based Scheduling

Operations are scheduled by priority to ensure critical operations complete first.

**Priority Levels**:

| Priority | Level | Operations | Rationale |
|----------|-------|------------|-----------|
| CRITICAL | 0 | `hid_press`, `hid_down`, `hid_up` | User interaction requires low latency |
| HIGH | 1 | `set_location`, `stop_location` | GPS simulation affects app behavior |
| NORMAL | 2 | `file_list`, `file_get`, `file_put`, `file_mkdir` | Standard file operations |
| LOW | 3 | `screenshot_metadata`, `ipa_install` | Non-interactive, can wait |

**Scheduling Behavior**:

- Priority levels are **advisory, not preemptive**
- Higher priority operations are dequeued first from the priority queue
- Once started, operations run to completion (no preemption)
- Same-priority operations processed in FIFO order

**Execution Guarantees**:

| Guarantee | Description |
|-----------|-------------|
| **CRITICAL reserved slots** | CRITICAL operations have 1 reserved pool slot |
| **No starvation** | LOW priority operations will eventually execute (within queue_timeout) |
| **Fair scheduling** | Same-priority operations processed in arrival order |

#### 5.8.2 Separate Semaphore Pools

Each operation type has its own semaphore pool to prevent head-of-line blocking.

| Pool | Max Concurrent | Operations |
|------|----------------|------------|
| `hid_pool` | 5 | All HID operations |
| `file_pool` | 2 | `file_get`, `file_put`, `file_put_preview`, `file_put_confirm`, `file_delete_preview`, `file_delete_confirm`, `file_rename_preview`, `file_rename_confirm`, `file_upload_preview`, `file_upload_confirm` |
| `location_pool` | 3 | `set_location`, `stop_location` |
| `admin_pool` | 1 | `ipa_install_preview`, `ipa_install_confirm`, `devmode` |

**Configuration**:

| Parameter | Value | Description |
|-----------|-------|-------------|
| `max_concurrent_ops` | 5 | **Global** maximum simultaneous operations across all pools |
| Pool-specific limits | Varies | Per-operation-type limits (see table above) |
| **Effective limit** | min(global, pool-specific) | Actual limit for each operation type |
| `queue_overflow_strategy` | `reject` | Behavior when limit reached |
| `queue_timeout` | 30 seconds | Time to wait for slot before rejection |

**Example**:
- `file_pool` has pool limit of 2
- `max_concurrent_ops` is 5
- Effective limit for file operations: min(5, 2) = **2**

#### 5.8.3 Request Tracking & Cancellation

All pending requests are tracked and can be cancelled on disconnect.

**Request Tracking**:

- Each request assigned unique `request_id`
- Track state: `PENDING`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`
- Store request metadata for debugging

**Cancellation on Disconnect**:

When connection is lost, all pending requests are cancelled with `CONNECTION_LOST` error:

```json
{
  "v": 1,
  "t": "err",
  "id": "<request_id>",
  "code": "CONNECTION_LOST",
  "msg": "Connection lost during request",
  "details": {
    "request_type": "file_get",
    "path": "/var/mobile/Documents/file.txt"
  }
}
```

**Cancellation Flow**:

```mermaid
sequenceDiagram
    participant Client as MCP Client
    participant Server as MCP Server
    participant Bridge as Bridge
    
    Client->>Server: Request A
    Server->>Bridge: Forward A
    Note over Server: Track request A
    
    Client-xServer: Connection lost
    Server->>Server: Detect disconnect
    Server->>Bridge: Cancel pending requests
    Server->>Server: Mark all pending as CANCELLED
    Note over Server: Return CONNECTION_LOST for all
```

#### 5.5.4 Validation Order (CRITICAL)

**Security Requirement**: Validation MUST occur in the following order to prevent unauthorized state probing:

```
1. Signature Validation → 2. Idempotency Check → 3. Execution
```

**Rationale**: If idempotency check occurs before signature validation, an attacker could probe system state by:
1. Sending requests with invalid signatures
2. Observing idempotency cache hit/miss responses
3. Inferring whether operations have been executed

**Correct Validation Flow**:

```mermaid
flowchart TD
    A[Request Received] --> B{Signature Valid?}
    B -->|No| C[Return AUTHENTICATION_FAILED]
    B -->|Yes| D{Idempotency Key Present?}
    D -->|No| F[Execute Operation]
    D -->|Yes| E{Key in Cache?}
    E -->|Yes| G[Return Cached Result]
    E -->|No| F
    F --> H[Cache Result if Idempotency Key]
    H --> I[Return Response]
```

**Implementation Notes**:

- Signature validation MUST complete before any idempotency cache lookup
- This applies to all operations that support idempotency keys
- See TDD-8 Section 8.1.3 for signature validation details

#### 5.5.5 Idempotency Keys

Prevent duplicate operations from retries or network issues.

**Idempotency Key Parameter**:

All mutating operations accept an optional `idempotency_key`:

| Field | Type | Description |
|-------|------|-------------|
| `idempotency_key` | string | Unique key for duplicate prevention |

**Idempotency Cache**:

- Cache size: 1000 entries (LRU eviction)
- TTL: 60 seconds
- Key format: `<operation_type>:<idempotency_key>`

**Behavior**:

1. If `idempotency_key` provided, check cache (AFTER signature validation)
2. If key exists and operation succeeded, return cached result
3. If key exists and operation failed, allow retry
4. If key not found, execute and cache result

**Example**:

```json
// First request
{
  "v": 1,
  "t": "file_delete_confirm",
  "id": "1a",
  "path": "/data/old.txt",
  "preview_token": "tok_abc123",
  "idempotency_key": "delete-old-txt-001"
}

// Response cached for 60 seconds

// Retry with same key - returns cached result
{
  "v": 1,
  "t": "ok",
  "id": "1b",
  "cached": true,
  "original_request_id": "1a"
}
```

**Supported Operations**:

| Operation | Idempotency Supported |
|-----------|----------------------|
| `file_delete_confirm` | Yes |
| `file_rename_confirm` | Yes |
| `file_upload_confirm` | Yes |
| `file_put_confirm` | Yes |
| `file_mkdir` | Yes |
| `ipa_install_confirm` | Yes |
| `set_location` | Yes |

#### 5.8.5 Behavior When Limit Reached

1. **Queue Mode**: New requests wait up to `queue_timeout` seconds for an available slot
2. **Reject Mode**: If no slot available within timeout, return error:
   ```json
   {
     "error": "CONCURRENCY_LIMIT_EXCEEDED",
     "code": "CONCURRENCY_LIMIT_EXCEEDED",
     "message": "Maximum concurrent operations (5) reached. Retry after a moment.",
     "details": {
       "retry_after": 5
     }
   }
   ```

### 5.6 Health Check Mechanism

**Heartbeat Configuration**:

| Parameter | Value |
|-----------|-------|
| Interval | 30 seconds |
| Timeout | 10 seconds |
| Max Failures | 3 |

**Process**:
1. Send `ping` request
2. Wait for `pong` response
3. If timeout, increment failure counter
4. If failures ≥ max, trigger reconnection

### 5.7 Graceful Shutdown

**Shutdown Sequence**:

1. Stop accepting new requests
2. Cancel pending requests with `cancelled` error
3. Send `disconnect` notification (if protocol supports)
4. Close socket connection
5. Clean up resources
6. Emit `on_disconnect` event
