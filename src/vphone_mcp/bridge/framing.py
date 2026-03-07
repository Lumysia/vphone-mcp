"""
Length-prefixed binary/JSON hybrid framing for vphone bridge.
Implements the wire protocol defined in TDD-3.
"""

import json
import struct
from typing import Any, TypedDict

from vphone_mcp.errors.exceptions import ProtocolError
from vphone_mcp.models.enums import HEADER_SIZE, MAX_MESSAGE_SIZE, PROTOCOL_VERSION


class FileDataMessage(TypedDict, total=False):
    """Binary file data response message structure."""

    v: int
    t: str
    id: str
    size: int
    encoding: str
    path: str


class FilePutMessage(TypedDict, total=False):
    """Binary file put request message structure."""

    v: int
    t: str
    id: str
    path: str
    size: int
    encoding: str
    permissions: str


class MessageTooLargeError(ProtocolError):
    """Message exceeds maximum allowed size."""

    def __init__(self, size: int, max_size: int) -> None:
        self.size = size
        self.max_size = max_size
        super().__init__(
            f"Message size {size} exceeds maximum {max_size} bytes",
            details={"size": size, "max_size": max_size},
        )


class FrameEncoder:
    """Encodes messages into length-prefixed frames."""

    @staticmethod
    def encode_json(message: dict[str, Any]) -> bytes:
        """Encode a JSON-only message with length prefix."""
        json_bytes = json.dumps(message, separators=(",", ":")).encode("utf-8")
        length = len(json_bytes)
        if length > MAX_MESSAGE_SIZE:
            raise MessageTooLargeError(length, MAX_MESSAGE_SIZE)
        return struct.pack(">I", length) + json_bytes

    @staticmethod
    def encode_binary(header: dict[str, Any], binary_data: bytes) -> bytes:
        """
        Encode a hybrid message with JSON header and binary payload.

        Binary data follows immediately after the closing brace
        with zero bytes of separation. No whitespace allowed.
        """
        json_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
        total_length = len(json_bytes) + len(binary_data)
        if total_length > MAX_MESSAGE_SIZE:
            raise MessageTooLargeError(total_length, MAX_MESSAGE_SIZE)
        return struct.pack(">I", total_length) + json_bytes + binary_data

    @staticmethod
    def encode_file_get(
        request_id: str,
        path: str,
        encoding: str = "base64",
        include_content: bool = True,
        max_size_mb: float | None = None,
    ) -> bytes:
        """
        Encode a file_get request (JSON-only frame).

        Args:
            request_id: Unique request identifier
            path: File path to retrieve
            encoding: Content encoding (base64, hex, metadata_only)
            include_content: Whether to include file content
            max_size_mb: Maximum file size in megabytes

        Returns:
            Encoded frame bytes
        """
        message: dict[str, Any] = {
            "v": PROTOCOL_VERSION,
            "t": "file_get",
            "id": request_id,
            "path": path,
            "encoding": encoding,
            "include_content": include_content,
        }
        if max_size_mb is not None:
            message["max_size_mb"] = max_size_mb
        return FrameEncoder.encode_json(message)

    @staticmethod
    def encode_file_data(
        request_id: str,
        path: str,
        binary_data: bytes,
        encoding: str = "base64",
    ) -> bytes:
        """
        Encode a file_data response (binary frame).

        Args:
            request_id: Unique request identifier matching the request
            path: File path that was retrieved
            binary_data: Raw binary file content
            encoding: Content encoding type

        Returns:
            Encoded frame bytes with JSON header + binary payload
        """
        header: FileDataMessage = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": request_id,
            "size": len(binary_data),
            "encoding": encoding,
            "path": path,
        }
        return FrameEncoder.encode_binary(header, binary_data)

    @staticmethod
    def encode_file_put(
        request_id: str,
        path: str,
        binary_data: bytes,
        encoding: str = "base64",
        permissions: str | None = None,
    ) -> bytes:
        """
        Encode a file_put request (binary frame).

        Args:
            request_id: Unique request identifier
            path: Destination file path
            binary_data: Raw binary file content to write
            encoding: Content encoding type
            permissions: Optional file permissions (e.g., "644", "755")

        Returns:
            Encoded frame bytes with JSON header + binary payload
        """
        header: FilePutMessage = {
            "v": PROTOCOL_VERSION,
            "t": "file_put",
            "id": request_id,
            "path": path,
            "size": len(binary_data),
            "encoding": encoding,
        }
        if permissions is not None:
            header["permissions"] = permissions
        return FrameEncoder.encode_binary(header, binary_data)


class FrameDecoder:
    """Decodes length-prefixed frames into messages."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self._expected_length: int | None = None

    def feed(self, data: bytes) -> None:
        """Add data to the decode buffer."""
        self._buffer.extend(data)

    def decode(self) -> tuple[dict[str, Any], bytes | None] | None:
        """
        Decode the next frame from the buffer.

        Returns:
            Tuple of (json_header, binary_data) if binary frame
            Tuple of (json_message, None) if JSON-only frame
            None if not enough data
        """
        if self._expected_length is None:
            if len(self._buffer) < HEADER_SIZE:
                return None
            self._expected_length = struct.unpack(">I", self._buffer[:HEADER_SIZE])[0]
            if self._expected_length > MAX_MESSAGE_SIZE:
                raise MessageTooLargeError(self._expected_length, MAX_MESSAGE_SIZE)

        if len(self._buffer) < HEADER_SIZE + self._expected_length:
            return None

        message_data = bytes(
            self._buffer[HEADER_SIZE : HEADER_SIZE + self._expected_length]
        )
        self._buffer = self._buffer[HEADER_SIZE + self._expected_length :]
        self._expected_length = None

        return self._decode_message(message_data)

    def _decode_message(self, data: bytes) -> tuple[dict[str, Any], bytes | None]:
        """
        Decode a message, detecting if it has binary payload.

        First finds the JSON header boundary, then determines if there
        is binary data following it based on the 'size' field.
        """
        depth = 0
        json_end = -1
        for i, byte in enumerate(data):
            if byte == ord("{"):
                depth += 1
            elif byte == ord("}"):
                depth -= 1
                if depth == 0:
                    json_end = i + 1
                    break

        if json_end == -1:
            try:
                return (json.loads(data.decode("utf-8")), None)
            except json.JSONDecodeError as e:
                raise ProtocolError(f"Invalid JSON message: {e}") from e

        json_bytes = data[:json_end]
        binary_data = data[json_end:]

        try:
            header = json.loads(json_bytes.decode("utf-8"))
        except json.JSONDecodeError as e:
            raise ProtocolError(f"Invalid JSON header in binary frame: {e}") from e

        if "size" in header:
            return (header, binary_data)

        if len(binary_data) == 0:
            return (header, None)

        return (header, binary_data)

    def reset(self) -> None:
        """Reset the decoder state."""
        self._buffer.clear()
        self._expected_length = None

    def has_pending_data(self) -> bool:
        """Check if there is pending data in the buffer."""
        return len(self._buffer) > 0

    def decode_file_data(self) -> tuple[FileDataMessage, bytes] | None:
        """
        Decode a file_data binary frame from the buffer.

        Returns:
            Tuple of (file_data_message, binary_payload) if complete frame available
            None if not enough data

        Raises:
            ProtocolError: If frame is not a file_data message or has invalid structure
        """
        result = self.decode()
        if result is None:
            return None

        header, binary_data = result

        if header.get("t") != "file_data":
            raise ProtocolError(f"Expected file_data message, got {header.get('t')}")

        if binary_data is None:
            binary_data = b""

        size = header.get("size", 0)
        if size != len(binary_data):
            raise ProtocolError(
                f"Size mismatch: header says {size} bytes, got {len(binary_data)}"
            )

        file_message: FileDataMessage = {
            "v": header.get("v", PROTOCOL_VERSION),
            "t": "file_data",
            "id": header.get("id", ""),
            "size": size,
            "encoding": header.get("encoding", "base64"),
            "path": header.get("path", ""),
        }
        return (file_message, binary_data)


def encode_frame(message: dict[str, Any], binary_data: bytes | None = None) -> bytes:
    """
    Encode a message as a length-prefixed frame.

    Args:
        message: JSON message dictionary
        binary_data: Optional binary payload

    Returns:
        Encoded frame bytes
    """
    if binary_data is not None:
        return FrameEncoder.encode_binary(message, binary_data)
    return FrameEncoder.encode_json(message)


def decode_frame(data: bytes) -> tuple[dict[str, Any], bytes | None] | None:
    """
    Decode a single frame from bytes.

    This is a convenience function for one-shot decoding.
    For streaming, use FrameDecoder class.

    Args:
        data: Raw frame bytes

    Returns:
        Tuple of (json_message, binary_data) or None if incomplete
    """
    decoder = FrameDecoder()
    decoder.feed(data)
    return decoder.decode()
