## 1. Executive Summary

### 1.1 Project Overview

vphone-mcp is a Model Context Protocol (MCP) server that provides AI agents with programmatic control over a virtualized iOS environment running on macOS 15+ via Apple's Virtualization.framework. The project implements a "Sidecar Bridge" pattern to expose vphone-cli's control primitives as FastMCP tools.

### 1.2 Key Technical Discovery

**Critical Architecture Finding**: vphone-cli uses **VirtIO Socket (vsock)** for host-guest communication, NOT TCP.

- **Transport**: AF_VSOCK (address family 40)
- **Port**: 1337 (VPHONED_PORT)
- **Host Role**: Client (connects to guest)
- **Guest Role**: Server (vphoned daemon listens)
- **Framing**: 4-byte big-endian length prefix + UTF-8 JSON payload
- **Maximum Payload**: 4 MB
- **Protocol Version**: 1

### 1.3 Scope

This TDD covers:
- Architecture decision and rationale
- Bridge protocol specification
- FastMCP tool definitions
- Connection lifecycle management
- Python project structure

### 1.4 Document Hierarchy (Source of Truth)

When conflicts arise between TDD documents, the following hierarchy determines the authoritative source:

| Priority | Document | Authority Domain |
|----------|----------|------------------|
| 1 | **TDD-3 (Protocol)** | Wire format, message types, framing, error codes |
| 2 | **TDD-4 (Tools)** | AI agent interface, input/output models, tool behavior |
| 3 | **TDD-8 (Security)** | Validation rules, path restrictions, authentication |
| 4 | Other TDDs | Supporting details, implementation guidance |

**Conflict Resolution Rules**:

| Conflict Type | Resolution |
|---------------|------------|
| Protocol field definition | TDD-3 wins |
| Tool input/output schema | TDD-4 wins |
| Security validation rule | TDD-8 wins |
| Error code meaning | TDD-3 wins |
| Tool behavior description | TDD-4 wins |

### 1.5 Phased Delivery Plan

Implementation is organized into phases to reduce risk and enable incremental delivery:

| Phase | Focus | Tools/Features | Risk Level |
|-------|-------|----------------|------------|
| **Phase 1** | Core Connectivity | `vphone_connect`, `vphone_disconnect`, `vphone_ping`, `vphone_version` | Low |
| **Phase 2** | HID Operations | `vphone_hid_press`, `vphone_hid_down`, `vphone_hid_up`, `vphone_home`, `vphone_power`, `vphone_volume_up`, `vphone_volume_down` | Low |
| **Phase 3** | Location Operations | `vphone_set_location`, `vphone_stop_location` | Low |
| **Phase 4** | File Operations | `vphone_file_list`, `vphone_file_download`, `vphone_file_upload_preview`, `vphone_file_upload_confirm`, `vphone_file_delete_preview`, `vphone_file_delete_confirm`, `vphone_file_rename_preview`, `vphone_file_rename_confirm`, `vphone_file_mkdir` | Medium |
| **Phase 5** | Developer Mode & IPA | `vphone_devmode_status`, `vphone_devmode_enable`, `vphone_ipa_install` | Medium |
| **Phase 6** | Advanced Features | Chunked transfer optimization, operation signing (optional) | Low |

**Phase Dependencies**:

```mermaid
flowchart LR
    P1[Phase 1: Core] --> P2[Phase 2: HID]
    P1 --> P3[Phase 3: Location]
    P1 --> P4[Phase 4: Files]
    P1 --> P5[Phase 5: Dev/IPA]
    P4 --> P6[Phase 6: Advanced]
    P5 --> P6
```
