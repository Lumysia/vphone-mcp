## 10. Appendices

### 10.1 HID Usage Reference

**Consumer Page (0x0C)**:

| Usage | Code | Function | Python Constant |
|-------|------|----------|-----------------|
| 0x30 | 48 | Power | `HIDUsage.POWER` |
| 0x40 | 64 | Home | `HIDUsage.HOME` |
| 0xE9 | 233 | Volume Up | `HIDUsage.VOLUME_UP` |
| 0xEA | 234 | Volume Down | `HIDUsage.VOLUME_DOWN` |

**Keyboard Page (0x07)**:

| Usage | Code | Function |
|-------|------|----------|
| 0x04 | 4 | A key |
| 0x05 | 5 | B key |
| ... | ... | (standard HID keyboard codes) |

**Agent-Safe Usage**:

```python
# Use named constants instead of raw integers
from vphone_mcp.models.enums import HIDPage, HIDUsage

# Press home button
vphone_hid_press(page=HIDPage.CONSUMER, usage=HIDUsage.HOME)

# Or use convenience tool
vphone_home()
```

### 10.2 Protocol Version History

| Version | Changes |
|---------|---------|
| 1.0.0 | Initial protocol |

### 10.3 Protocol Examples

#### 10.3.1 Handshake with Feature Negotiation

```json
// Request
{
  "v": 1,
  "t": "hello",
  "auth": "Bearer abc123..."
}

// Response
{
  "v": 1,
  "t": "hello",
  "name": "vphoned",
  "features": ["hid", "location", "file", "devmode", "ipa_install"],
  "min_v": 1,
  "max_v": 1
}
```

#### 10.3.2 Concurrent Requests with Out-of-Order Responses

```json
// Request A
{
  "v": 1,
  "t": "file_list",
  "id": "a1",
  "path": "/var/mobile/Documents"
}

// Request B (sent before A's response)
{
  "v": 1,
  "t": "hid",
  "id": "b1",
  "page": 12,
  "usage": 64
}

// Response B (may arrive first)
{
  "v": 1,
  "t": "ok",
  "id": "b1"
}

// Response A (may arrive later)
{
  "v": 1,
  "t": "ok",
  "id": "a1",
  "entries": [...]
}
```

#### 10.3.3 Chunked File Download

```json
// Request first chunk
{
  "v": 1,
  "t": "file_get",
  "id": "c1",
  "path": "/var/mobile/Documents/large.db",
  "offset": 0,
  "length": 2097152
}

// Response with chunk info
{
  "v": 1,
  "t": "file_data",
  "id": "c1",
  "size": 2097152,
  "chunk_info": {
    "offset": 0,
    "length": 2097152,
    "total_size": 10485760
  }
}
// Followed by 2 MB of binary data

// Request next chunk
{
  "v": 1,
  "t": "file_get",
  "id": "c2",
  "path": "/var/mobile/Documents/large.db",
  "offset": 2097152,
  "length": 2097152
}
```

#### 10.3.4 Two-Step Deletion

```json
// Step 1: Preview
{
  "v": 1,
  "t": "file_delete_preview",
  "id": "d1",
  "path": "/var/mobile/Documents/old_folder"
}

// Preview Response
{
  "v": 1,
  "t": "ok",
  "id": "d1",
  "would_delete": [
    "/var/mobile/Documents/old_folder",
    "/var/mobile/Documents/old_folder/file1.txt",
    "/var/mobile/Documents/old_folder/file2.txt"
  ],
  "affected_count": 3,
  "affected_size": 524288,
  "preview_token": "tok_abc123...",
  "token_expires": 1709834867.0
}

// Step 2: Confirm (with token)
{
  "v": 1,
  "t": "file_delete_confirm",
  "id": "d2",
  "path": "/var/mobile/Documents/old_folder",
  "preview_token": "tok_abc123...",
  "confirm": true
}

// Confirm Response
{
  "v": 1,
  "t": "ok",
  "id": "d2",
  "deleted": true,
  "deleted_count": 3,
  "freed_size": 524288
}
```

#### 10.3.5 Two-Step Rename

```json
// Step 1: Preview
{
  "v": 1,
  "t": "file_rename_preview",
  "id": "r1",
  "from": "/var/mobile/Documents/old.txt",
  "to": "/var/mobile/Documents/new.txt"
}

// Preview Response
{
  "v": 1,
  "t": "ok",
  "id": "r1",
  "would_overwrite": false,
  "affected_files": ["/var/mobile/Documents/old.txt"],
  "preview_token": "tok_def456...",
  "token_expires": 1709834867.0
}

// Step 2: Confirm
{
  "v": 1,
  "t": "file_rename_confirm",
  "id": "r2",
  "from": "/var/mobile/Documents/old.txt",
  "to": "/var/mobile/Documents/new.txt",
  "preview_token": "tok_def456...",
  "confirm": true
}
```

#### 10.3.6 Two-Step Upload

```json
// Step 1: Preview
{
  "v": 1,
  "t": "file_upload_preview",
  "id": "u1",
  "path": "/var/mobile/Documents/new.txt",
  "size": 2048
}

// Preview Response
{
  "v": 1,
  "t": "ok",
  "id": "u1",
  "would_overwrite": false,
  "available_space": 1073741824,
  "preview_token": "tok_ghi789...",
  "token_expires": 1709834867.0
}

// Step 2: Confirm (with binary data)
{
  "v": 1,
  "t": "file_upload_confirm",
  "id": "u2",
  "path": "/var/mobile/Documents/new.txt",
  "size": 2048,
  "perm": "644",
  "preview_token": "tok_ghi789..."
}
// Followed by 2048 bytes of binary data
```

#### 10.3.7 Structured Error Response

```json
{
  "v": 1,
  "t": "err",
  "id": "e1",
  "code": "FORBIDDEN_PATH",
  "msg": "Access to path is blocked by security policy",
  "details": {
    "path": "/var/Keychains/keychain.db",
    "reason": "blacklist",
    "allowed_paths": [
      "/var/mobile/Documents",
      "/var/mobile/Media/DCIM",
      "/var/mobile/Media/Pictures",
      "/var/tmp"
    ]
  }
}
```

### 10.4 References

- [vphone-cli Repository](https://github.com/Lakr233/vphone-cli)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Apple Virtualization.framework](https://developer.apple.com/documentation/virtualization)
- [HID Usage Tables](https://usb.org/sites/default/files/hut1_4.pdf)
