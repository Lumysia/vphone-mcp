## 9. Testing Strategy

### 9.1 Test Categories

| Category | Focus | Tools |
|----------|-------|-------|
| Unit | Individual functions, models | pytest, mock |
| Integration | Bridge client, protocol | pytest, fake socket |
| End-to-End | Full MCP tool execution | pytest, real bridge |
| Protocol Compliance | Protocol version, message format | pytest, protocol fuzzer |
| Security | Auth, path validation, rate limiting | pytest, security scanner |
| State Machine | All state transitions | pytest, hypothesis |
| Concurrency | Pool limits, priority scheduling | pytest, asyncio |
| Failure Recovery | Disconnect, timeout, reconnect | pytest, fault injection |

### 9.2 Test Coverage Requirements

| Module | Minimum Coverage |
|--------|------------------|
| `bridge/` | 90% |
| `tools/` | 85% |
| `models/` | 95% |
| `state/` | 90% |
| `errors/` | 100% |

### 9.3 Mock Strategy

- Mock bridge socket for unit tests
- Mock vphoned responses for integration tests
- Use recorded fixtures for end-to-end tests

### 9.4 Protocol Compliance Tests

#### 9.4.1 Version Negotiation Tests

| Test Case | Description |
|-----------|-------------|
| `test_version_match` | Client version within server range |
| `test_version_too_old` | Client version below min_v |
| `test_version_too_new` | Client version above max_v |
| `test_feature_negotiation` | Features array correctly parsed |
| `test_unknown_field_ignored` | Unknown fields do not cause errors |

#### 9.4.2 Message Format Tests

| Test Case | Description |
|-----------|-------------|
| `test_valid_json_framing` | Correct length-prefixed JSON |
| `test_binary_framing` | Binary data follows JSON header |
| `test_max_payload_size` | Reject payloads > 4 MB |
| `test_malformed_json` | Return PROTOCOL_ERROR |

### 9.5 Security Model Tests

#### 9.5.1 Authentication Tests

| Test Case | Description |
|-----------|-------------|
| `test_valid_token` | Valid token in hello handshake |
| `test_invalid_token` | Invalid token returns AUTHENTICATION_FAILED |
| `test_missing_token` | Missing auth field returns error |
| `test_session_persistence` | Session remains authenticated |
| `test_no_per_request_auth` | No auth needed after handshake |

#### 9.5.2 Path Validation Tests

| Test Case | Description |
|-----------|-------------|
| `test_whitelist_allowed` | Paths under allowed directories |
| `test_blacklist_blocked` | Paths in blocked directories |
| `test_path_traversal` | `..` sequences rejected |
| `test_exact_component_match` | `/var/mobile/Documents2` does not match `/var/mobile/Documents` |
| `test_symlink_resolution` | Symlinks resolved on guest side |
| `test_symlink_to_blocked` | Symlink to blocked path rejected |
| `test_unicode_normalization` | Unicode paths normalized to NFC |
| `test_relative_path_rejected` | Relative paths rejected |

#### 9.5.3 Rate Limiting Tests

| Test Case | Description |
|-----------|-------------|
| `test_rate_limit_enforced` | Requests over limit rejected |
| `test_rate_limit_window` | Window resets correctly |
| `test_rate_limit_headers` | Headers included in response |

### 9.6 State Machine Tests

#### 9.6.1 State Transition Tests

| Test Case | Description |
|-----------|-------------|
| `test_disconnected_to_connecting` | connect() triggers transition |
| `test_connecting_to_connected` | Handshake success |
| `test_connecting_to_error` | Handshake failure |
| `test_connected_to_disconnected` | Explicit disconnect |
| `test_connected_to_reconnecting` | Connection lost |
| `test_reconnecting_to_connected` | Reconnect success |
| `test_reconnecting_to_error` | Max retries exceeded |
| `test_error_to_disconnected` | Reset |

#### 9.6.2 Request Handling During Transitions

| Test Case | Description |
|-----------|-------------|
| `test_pending_requests_cancelled` | CONNECTION_LOST returned |
| `test_new_requests_rejected` | CONNECTION_UNAVAILABLE during reconnect |

### 9.7 Concurrency Tests

#### 9.7.1 Pool Limit Tests

| Test Case | Description |
|-----------|-------------|
| `test_hid_pool_limit` | Max 5 concurrent HID ops |
| `test_file_pool_limit` | Max 2 concurrent file ops |
| `test_global_limit` | Global limit enforced |
| `test_queue_timeout` | Requests timeout waiting for slot |

#### 9.7.2 Priority Scheduling Tests

| Test Case | Description |
|-----------|-------------|
| `test_critical_priority_first` | CRITICAL ops scheduled first |
| `test_no_starvation` | LOW priority eventually runs |
| `test_reserved_slot` | CRITICAL has reserved slot |

### 9.8 Failure Recovery Tests

#### 9.8.1 Disconnect Recovery Tests

| Test Case | Description |
|-----------|-------------|
| `test_automatic_reconnect` | Reconnect after disconnect |
| `test_exponential_backoff` | Backoff increases correctly |
| `test_max_retries` | Error after max retries |

#### 9.8.2 Timeout Tests

| Test Case | Description |
|-----------|-------------|
| `test_request_timeout` | Request times out |
| `test_connection_timeout` | Connection attempt times out |
