"""
Tests for length-prefixed binary/JSON hybrid framing.
"""

import struct

import pytest

from vphone_mcp.bridge.framing import (
    FrameDecoder,
    FrameEncoder,
    MessageTooLargeError,
    decode_frame,
    encode_frame,
)
from vphone_mcp.models.enums import MAX_MESSAGE_SIZE, PROTOCOL_VERSION


class TestFrameEncoder:
    """Tests for FrameEncoder."""

    def test_encode_json_simple(self) -> None:
        """Test encoding a simple JSON message."""
        message = {"type": "ping"}
        encoded = FrameEncoder.encode_json(message)

        assert len(encoded) > 4
        length = struct.unpack(">I", encoded[:4])[0]
        assert length == len(encoded) - 4

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded == message

    def test_encode_json_compact(self) -> None:
        """Test that JSON is encoded without whitespace."""
        message = {"type": "test", "data": {"nested": "value"}}
        encoded = FrameEncoder.encode_json(message)

        json_bytes = encoded[4:]
        assert b"\n" not in json_bytes
        assert b" " not in json_bytes

    def test_encode_json_max_size(self) -> None:
        """Test that oversized messages raise error."""
        large_message = {"data": "x" * (MAX_MESSAGE_SIZE + 1)}
        with pytest.raises(MessageTooLargeError):
            FrameEncoder.encode_json(large_message)

    def test_encode_binary(self) -> None:
        """Test encoding a binary frame with JSON header."""
        header = {"type": "file_get", "path": "/test"}
        binary_data = b"\x00\x01\x02\x03\x04\x05"

        encoded = FrameEncoder.encode_binary(header, binary_data)

        assert len(encoded) > 4
        length = struct.unpack(">I", encoded[:4])[0]
        assert length == len(encoded) - 4

        json_end = encoded.find(b"}", 4)
        assert json_end > 4
        assert encoded[json_end + 1 : json_end + 1 + len(binary_data)] == binary_data

    def test_encode_binary_zero_separation(self) -> None:
        """Test that binary data has zero bytes of separation from JSON."""
        header = {"type": "test"}
        binary_data = b"\xff\xfe\xfd"

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.find(b"}", 4)
        assert encoded[json_end + 1] == binary_data[0]

    def test_encode_binary_max_size(self) -> None:
        """Test that oversized binary messages raise error."""
        header = {"type": "test"}
        binary_data = b"x" * (MAX_MESSAGE_SIZE + 1)

        with pytest.raises(MessageTooLargeError):
            FrameEncoder.encode_binary(header, binary_data)


class TestFrameDecoder:
    """Tests for FrameDecoder."""

    def test_decode_json_message(self) -> None:
        """Test decoding a JSON-only message."""
        message = {"type": "ping", "id": "test123"}
        encoded = FrameEncoder.encode_json(message)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_msg, binary = result
        assert decoded_msg == message
        assert binary is None

    def test_decode_binary_message(self) -> None:
        """Test decoding a binary frame."""
        header = {"type": "file_get", "id": "test"}
        binary_data = b"\x00\x01\x02\x03"
        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_header == header
        assert decoded_binary == binary_data

    def test_decode_partial(self) -> None:
        """Test that partial messages return None."""
        message = {"type": "ping"}
        encoded = FrameEncoder.encode_json(message)

        decoder = FrameDecoder()
        decoder.feed(encoded[:5])

        result = decoder.decode()
        assert result is None

        decoder.feed(encoded[5:])
        result = decoder.decode()

        assert result is not None

    def test_decode_multiple_messages(self) -> None:
        """Test decoding multiple messages from buffer."""
        msg1 = {"type": "ping", "id": "1"}
        msg2 = {"type": "pong", "id": "2"}

        encoded1 = FrameEncoder.encode_json(msg1)
        encoded2 = FrameEncoder.encode_json(msg2)

        decoder = FrameDecoder()
        decoder.feed(encoded1 + encoded2)

        result1 = decoder.decode()
        assert result1 is not None
        assert result1[0] == msg1

        result2 = decoder.decode()
        assert result2 is not None
        assert result2[0] == msg2

    def test_decode_too_large(self) -> None:
        """Test that oversized messages raise error."""
        length = MAX_MESSAGE_SIZE + 1
        encoded = struct.pack(">I", length) + b"{}"

        decoder = FrameDecoder()
        decoder.feed(encoded)

        with pytest.raises(MessageTooLargeError):
            decoder.decode()

    def test_reset(self) -> None:
        """Test that reset clears the buffer."""
        message = {"type": "ping"}
        encoded = FrameEncoder.encode_json(message)

        decoder = FrameDecoder()
        decoder.feed(encoded)

        decoder.reset()

        assert len(decoder._buffer) == 0
        assert decoder._expected_length is None

    def test_has_pending_data(self) -> None:
        """Test checking for pending data."""
        message = {"type": "ping"}
        encoded = FrameEncoder.encode_json(message)

        decoder = FrameDecoder()
        decoder.feed(encoded[:5])

        assert decoder.has_pending_data()

        decoder.reset()

        assert not decoder.has_pending_data()

    def test_decode_empty_buffer(self) -> None:
        """Test decoding with empty buffer returns None."""
        decoder = FrameDecoder()

        result = decoder.decode()

        assert result is None

    def test_decode_partial_header(self) -> None:
        """Test decoding with partial header returns None."""
        decoder = FrameDecoder()
        decoder.feed(b"\x00\x00\x00")

        result = decoder.decode()

        assert result is None


class TestConvenienceFunctions:
    """Tests for convenience functions."""

    def test_encode_frame(self) -> None:
        """Test encode_frame convenience function."""
        message = {"type": "test"}
        encoded = encode_frame(message)

        assert isinstance(encoded, bytes)
        assert len(encoded) > 4

    def test_decode_frame(self) -> None:
        """Test decode_frame convenience function."""
        message = {"type": "test", "id": "123"}
        encoded = encode_frame(message)

        decoded, binary = decode_frame(encoded)

        assert decoded == message
        assert binary is None

    def test_encode_frame_with_binary(self) -> None:
        """Test encode_frame with binary data."""
        message = {"type": "file_data"}
        binary_data = b"\x00\x01\x02\x03"
        encoded = encode_frame(message, binary_data)

        decoded, binary = decode_frame(encoded)

        assert decoded == message
        assert binary == binary_data


class TestMessageTooLargeError:
    """Tests for MessageTooLargeError."""

    def test_error_properties(self) -> None:
        """Test error has correct properties."""
        error = MessageTooLargeError(100, 50)

        assert error.size == 100
        assert error.max_size == 50
        assert "100" in str(error)
        assert "50" in str(error)

    def test_error_details(self) -> None:
        """Test error includes details."""
        error = MessageTooLargeError(100, 50)

        assert error.details is not None
        assert error.details["size"] == 100
        assert error.details["max_size"] == 50


class TestFileGetRequestEncoding:
    """Tests for file_get request encoding (JSON-only frame)."""

    def test_file_get_request_basic(self) -> None:
        """Test basic file_get request encoding."""
        message = {
            "v": PROTOCOL_VERSION,
            "t": "file_get",
            "id": "1a",
            "path": "/var/mobile/Documents/file.txt",
            "encoding": "base64",
            "include_content": True,
        }
        encoded = FrameEncoder.encode_json(message)

        assert len(encoded) > 4
        length = struct.unpack(">I", encoded[:4])[0]
        assert length == len(encoded) - 4

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded["t"] == "file_get"
        assert decoded["path"] == "/var/mobile/Documents/file.txt"
        assert decoded["encoding"] == "base64"

    def test_file_get_request_with_max_size(self) -> None:
        """Test file_get request with max_size_mb field."""
        message = {
            "v": PROTOCOL_VERSION,
            "t": "file_get",
            "id": "2b",
            "path": "/var/mobile/Documents/large.bin",
            "encoding": "base64",
            "include_content": True,
            "max_size_mb": 3.0,
        }
        encoded = FrameEncoder.encode_json(message)

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded["max_size_mb"] == 3.0

    def test_file_get_request_metadata_only(self) -> None:
        """Test file_get request for metadata only."""
        message = {
            "v": PROTOCOL_VERSION,
            "t": "file_get",
            "id": "3c",
            "path": "/var/mobile/Documents/file.txt",
            "encoding": "metadata_only",
        }
        encoded = FrameEncoder.encode_json(message)

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded["encoding"] == "metadata_only"


class TestFileDataResponseEncoding:
    """Tests for file_data response encoding (binary frame)."""

    def test_file_data_response_basic(self) -> None:
        """Test basic file_data response with binary payload."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "1a",
            "size": 1024,
            "encoding": "base64",
            "path": "/var/mobile/Documents/file.txt",
        }
        binary_data = b"\x00\x01\x02\x03" * 256

        encoded = FrameEncoder.encode_binary(header, binary_data)

        assert len(encoded) > 4
        length = struct.unpack(">I", encoded[:4])[0]
        assert length == len(encoded) - 4

        json_end = encoded.find(b"}", 4)
        assert json_end > 4

        import json

        decoded_header = json.loads(encoded[4 : json_end + 1].decode("utf-8"))
        assert decoded_header["t"] == "file_data"
        assert decoded_header["size"] == 1024

        extracted_binary = encoded[json_end + 1 :]
        assert extracted_binary == binary_data

    def test_file_data_response_zero_separation(self) -> None:
        """Test that binary data follows immediately after JSON header with zero separation."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "test",
            "size": 4,
        }
        binary_data = b"\xff\xfe\xfd\xfc"

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.rfind(b"}")
        assert json_end > 4

        assert encoded[json_end + 1] == binary_data[0]
        assert encoded[json_end + 1 : json_end + 1 + len(binary_data)] == binary_data

    def test_file_data_response_size_matches_binary(self) -> None:
        """Test that size field in header matches actual binary length."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "size-test",
            "size": 512,
        }
        binary_data = b"\x42" * 512

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.rfind(b"}")
        extracted_binary = encoded[json_end + 1 :]
        assert len(extracted_binary) == header["size"]

    def test_file_data_response_empty_binary(self) -> None:
        """Test file_data response with empty binary payload."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "empty",
            "size": 0,
            "path": "/var/mobile/empty.txt",
        }
        binary_data = b""

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.rfind(b"}")
        extracted_binary = encoded[json_end + 1 :]
        assert extracted_binary == b""


class TestFilePutRequestEncoding:
    """Tests for file_put request encoding (binary frame)."""

    def test_file_put_request_basic(self) -> None:
        """Test basic file_put request with binary payload."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_put",
            "id": "2b",
            "path": "/var/mobile/Documents/new.txt",
            "size": 512,
            "encoding": "base64",
        }
        binary_data = b"\x41" * 512

        encoded = FrameEncoder.encode_binary(header, binary_data)

        assert len(encoded) > 4
        length = struct.unpack(">I", encoded[:4])[0]
        assert length == len(encoded) - 4

        json_end = encoded.rfind(b"}")
        assert json_end > 4

        import json

        decoded_header = json.loads(encoded[4 : json_end + 1].decode("utf-8"))
        assert decoded_header["t"] == "file_put"
        assert decoded_header["path"] == "/var/mobile/Documents/new.txt"
        assert decoded_header["size"] == 512

        extracted_binary = encoded[json_end + 1 :]
        assert extracted_binary == binary_data

    def test_file_put_request_with_permissions(self) -> None:
        """Test file_put request with permissions field."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_put",
            "id": "perm-test",
            "path": "/var/mobile/Documents/script.sh",
            "size": 100,
            "encoding": "base64",
            "permissions": "755",
        }
        binary_data = b"#!/bin/sh\necho hello\n" + b"\x00" * 88

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.rfind(b"}")
        import json

        decoded_header = json.loads(encoded[4 : json_end + 1].decode("utf-8"))
        assert decoded_header["permissions"] == "755"

    def test_file_put_request_zero_separation(self) -> None:
        """Test that binary data follows immediately after JSON header."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_put",
            "id": "zero-sep",
            "path": "/var/mobile/test.bin",
            "size": 8,
        }
        binary_data = b"\x00\x01\x02\x03\x04\x05\x06\x07"

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.rfind(b"}")
        assert encoded[json_end + 1] == binary_data[0]


class TestFileFrameDecoding:
    """Tests for decoding file transfer frames."""

    def test_decode_file_data_frame(self) -> None:
        """Test decoding a file_data binary frame."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "decode-test",
            "size": 16,
            "encoding": "base64",
        }
        binary_data = (
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
        )

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_header["t"] == "file_data"
        assert decoded_header["size"] == 16
        assert decoded_binary == binary_data

    def test_decode_file_put_frame(self) -> None:
        """Test decoding a file_put binary frame."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_put",
            "id": "put-decode",
            "path": "/var/mobile/upload.bin",
            "size": 32,
        }
        binary_data = b"\xff" * 32

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_header["t"] == "file_put"
        assert decoded_binary == binary_data

    def test_decode_truncated_frame(self) -> None:
        """Test that truncated frames return None."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "truncated",
            "size": 100,
        }
        binary_data = b"\x00" * 100

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded[:20])

        result = decoder.decode()
        assert result is None

    def test_decode_partial_then_complete(self) -> None:
        """Test decoding after receiving complete data."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "partial",
            "size": 50,
        }
        binary_data = b"\x42" * 50

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded[:10])

        result = decoder.decode()
        assert result is None

        decoder.feed(encoded[10:])

        result = decoder.decode()
        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_binary == binary_data


class TestFileFrameEdgeCases:
    """Tests for edge cases in file transfer framing."""

    def test_empty_binary_payload(self) -> None:
        """Test encoding and decoding empty binary payload."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "empty",
            "size": 0,
        }
        binary_data = b""

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_binary == b""

    def test_large_binary_payload(self) -> None:
        """Test encoding and decoding large binary payload near 3MB limit."""
        size = 3 * 1024 * 1024 - 100
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "large",
            "size": size,
        }
        binary_data = b"\x55" * size

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert len(decoded_binary) == size
        assert decoded_binary == binary_data

    def test_invalid_json_header_missing_brace(self) -> None:
        """Test that invalid JSON header without closing brace raises error."""
        invalid_frame = struct.pack(">I", 20) + b'{"v":1,"t":"file_data'

        decoder = FrameDecoder()
        decoder.feed(invalid_frame)

        from vphone_mcp.errors.exceptions import ProtocolError

        with pytest.raises(ProtocolError):
            decoder.decode()

    def test_json_header_with_nested_braces(self) -> None:
        """Test decoding JSON header with nested braces."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "nested",
            "size": 4,
            "metadata": {"nested": {"deep": "value"}},
        }
        binary_data = b"\x00\x01\x02\x03"

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_header["metadata"]["nested"]["deep"] == "value"
        assert decoded_binary == binary_data

    def test_binary_data_starts_with_brace(self) -> None:
        """Test binary data that happens to start with brace character."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "brace-start",
            "size": 4,
        }
        binary_data = b"{abc"

        encoded = FrameEncoder.encode_binary(header, binary_data)

        json_end = encoded.rfind(b"}", 4)
        assert json_end > 4

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert decoded_binary == binary_data

    def test_size_field_validation(self) -> None:
        """Test that size field matches actual binary length."""
        header = {
            "v": PROTOCOL_VERSION,
            "t": "file_data",
            "id": "size-check",
            "size": 100,
        }
        binary_data = b"\x00" * 50

        encoded = FrameEncoder.encode_binary(header, binary_data)

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode()

        assert result is not None
        decoded_header, decoded_binary = result
        assert len(decoded_binary) == 50


class TestFileTransferMethods:
    """Tests for file transfer specific encoding/decoding methods."""

    def test_encode_file_get_basic(self) -> None:
        """Test encode_file_get method."""
        encoded = FrameEncoder.encode_file_get(
            request_id="test-123",
            path="/var/mobile/Documents/file.txt",
        )

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded["t"] == "file_get"
        assert decoded["id"] == "test-123"
        assert decoded["path"] == "/var/mobile/Documents/file.txt"
        assert decoded["encoding"] == "base64"
        assert decoded["include_content"] is True

    def test_encode_file_get_with_max_size(self) -> None:
        """Test encode_file_get with max_size_mb parameter."""
        encoded = FrameEncoder.encode_file_get(
            request_id="test-456",
            path="/var/mobile/large.bin",
            max_size_mb=3.0,
        )

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded["max_size_mb"] == 3.0

    def test_encode_file_get_metadata_only(self) -> None:
        """Test encode_file_get for metadata only."""
        encoded = FrameEncoder.encode_file_get(
            request_id="meta-1",
            path="/var/mobile/file.txt",
            encoding="metadata_only",
            include_content=False,
        )

        import json

        decoded = json.loads(encoded[4:].decode("utf-8"))
        assert decoded["encoding"] == "metadata_only"
        assert decoded["include_content"] is False

    def test_encode_file_data_basic(self) -> None:
        """Test encode_file_data method."""
        binary_data = b"\x00\x01\x02\x03\x04\x05"
        encoded = FrameEncoder.encode_file_data(
            request_id="data-1",
            path="/var/mobile/file.bin",
            binary_data=binary_data,
        )

        json_end = encoded.rfind(b"}")
        assert json_end > 4

        import json

        header = json.loads(encoded[4 : json_end + 1].decode("utf-8"))
        assert header["t"] == "file_data"
        assert header["id"] == "data-1"
        assert header["size"] == 6
        assert header["path"] == "/var/mobile/file.bin"

        extracted_binary = encoded[json_end + 1 :]
        assert extracted_binary == binary_data

    def test_encode_file_data_zero_separation(self) -> None:
        """Test that encode_file_data has zero separation."""
        binary_data = b"\xff\xfe\xfd\xfc"
        encoded = FrameEncoder.encode_file_data(
            request_id="zero-test",
            path="/test",
            binary_data=binary_data,
        )

        json_end = encoded.rfind(b"}")
        assert encoded[json_end + 1] == binary_data[0]

    def test_encode_file_put_basic(self) -> None:
        """Test encode_file_put method."""
        binary_data = b"Hello, World!"
        encoded = FrameEncoder.encode_file_put(
            request_id="put-1",
            path="/var/mobile/new.txt",
            binary_data=binary_data,
        )

        json_end = encoded.rfind(b"}")
        assert json_end > 4

        import json

        header = json.loads(encoded[4 : json_end + 1].decode("utf-8"))
        assert header["t"] == "file_put"
        assert header["id"] == "put-1"
        assert header["path"] == "/var/mobile/new.txt"
        assert header["size"] == 13

        extracted_binary = encoded[json_end + 1 :]
        assert extracted_binary == binary_data

    def test_encode_file_put_with_permissions(self) -> None:
        """Test encode_file_put with permissions."""
        binary_data = b"#!/bin/sh\n"
        encoded = FrameEncoder.encode_file_put(
            request_id="put-perm",
            path="/var/mobile/script.sh",
            binary_data=binary_data,
            permissions="755",
        )

        json_end = encoded.rfind(b"}")
        import json

        header = json.loads(encoded[4 : json_end + 1].decode("utf-8"))
        assert header["permissions"] == "755"

    def test_decode_file_data_method(self) -> None:
        """Test decode_file_data method."""
        binary_data = b"\x00\x01\x02\x03\x04\x05\x06\x07"
        encoded = FrameEncoder.encode_file_data(
            request_id="decode-test",
            path="/var/mobile/test.bin",
            binary_data=binary_data,
        )

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode_file_data()

        assert result is not None
        file_message, extracted_binary = result
        assert file_message["t"] == "file_data"
        assert file_message["id"] == "decode-test"
        assert file_message["size"] == 8
        assert extracted_binary == binary_data

    def test_decode_file_data_empty_payload(self) -> None:
        """Test decode_file_data with empty payload."""
        encoded = FrameEncoder.encode_file_data(
            request_id="empty",
            path="/var/mobile/empty.txt",
            binary_data=b"",
        )

        decoder = FrameDecoder()
        decoder.feed(encoded)
        result = decoder.decode_file_data()

        assert result is not None
        file_message, extracted_binary = result
        assert file_message["size"] == 0
        assert extracted_binary == b""

    def test_decode_file_data_wrong_type(self) -> None:
        """Test decode_file_data raises error for wrong message type."""
        encoded = FrameEncoder.encode_file_get(
            request_id="wrong",
            path="/test",
        )

        decoder = FrameDecoder()
        decoder.feed(encoded)

        from vphone_mcp.errors.exceptions import ProtocolError

        with pytest.raises(ProtocolError, match="Expected file_data message"):
            decoder.decode_file_data()

    def test_decode_file_data_partial(self) -> None:
        """Test decode_file_data returns None for partial data."""
        binary_data = b"\x00" * 100
        encoded = FrameEncoder.encode_file_data(
            request_id="partial",
            path="/test",
            binary_data=binary_data,
        )

        decoder = FrameDecoder()
        decoder.feed(encoded[:10])

        result = decoder.decode_file_data()
        assert result is None
