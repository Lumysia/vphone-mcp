"""
Tests for File System Input/Output Models per TDD-4 specifications.
"""

from datetime import datetime

import pytest
from pydantic import ValidationError

from vphone_mcp.models.enums import FileEncoding, FileType
from vphone_mcp.models.inputs import (
    FileDeleteConfirmInput,
    FileDeletePreviewInput,
    FileGetInput,
    FileListInput,
    FileMkdirInput,
    FilePutInput,
    FileRenameConfirmInput,
    FileRenamePreviewInput,
    ScreenshotMetadataInput,
)
from vphone_mcp.models.outputs import (
    FileDeleteConfirmOutput,
    FileDeletePreviewOutput,
    FileGetOutput,
    FileInfo,
    FileListOutput,
    FileMetadata,
    FileMkdirOutput,
    FilePutOutput,
    FilePutPreviewOutput,
    FileRenameConfirmOutput,
    FileRenamePreviewOutput,
    ScreenshotMetadataOutput,
)


class TestFileEncoding:
    """Tests for FileEncoding enum."""

    def test_base64_value(self):
        assert FileEncoding.BASE64.value == "base64"

    def test_hex_value(self):
        assert FileEncoding.HEX.value == "hex"

    def test_all_values_exist(self):
        assert len(FileEncoding) >= 2


class TestFileType:
    """Tests for FileType enum."""

    def test_file_value(self):
        assert FileType.FILE.value == "file"

    def test_directory_value(self):
        assert FileType.DIRECTORY.value == "directory"

    def test_symlink_value(self):
        assert FileType.SYMLINK.value == "symlink"


class TestFileListInput:
    """Tests for FileListInput model."""

    def test_create_with_valid_data(self):
        model = FileListInput(path="/var/mobile/test")
        assert model.path == "/var/mobile/test"
        assert model.recursive is False

    def test_create_with_recursive_true(self):
        model = FileListInput(path="/var/mobile/test", recursive=True)
        assert model.recursive is True

    def test_serialization_to_dict(self):
        model = FileListInput(path="/var/mobile/test", recursive=True)
        data = model.model_dump()
        assert data["path"] == "/var/mobile/test"
        assert data["recursive"] is True

    def test_serialization_to_json(self):
        model = FileListInput(path="/var/mobile/test")
        json_str = model.model_dump_json()
        assert "/var/mobile/test" in json_str

    def test_deserialization_from_dict(self):
        data = {"path": "/var/mobile/test", "recursive": True}
        model = FileListInput(**data)
        assert model.path == "/var/mobile/test"
        assert model.recursive is True

    def test_extra_fields_forbidden(self):
        data = {"path": "/var/mobile/test", "extra_field": "value"}
        with pytest.raises(ValidationError):
            FileListInput(**data)


class TestFileGetInput:
    """Tests for FileGetInput model."""

    def test_create_with_valid_data(self):
        model = FileGetInput(path="/var/mobile/test.txt")
        assert model.path == "/var/mobile/test.txt"
        assert model.encoding == FileEncoding.BASE64
        assert model.include_content is True
        assert model.max_size_mb == 3.0
        assert model.follow_symlinks is False
        assert model.offset == 0
        assert model.length == 0

    def test_create_with_custom_values(self):
        model = FileGetInput(
            path="/var/mobile/test.txt",
            encoding=FileEncoding.HEX,
            include_content=False,
            max_size_mb=2.0,
            follow_symlinks=True,
            offset=100,
            length=500,
        )
        assert model.encoding == FileEncoding.HEX
        assert model.include_content is False
        assert model.max_size_mb == 2.0
        assert model.follow_symlinks is True
        assert model.offset == 100
        assert model.length == 500

    def test_max_size_mb_exceeds_limit(self):
        with pytest.raises(ValidationError):
            FileGetInput(path="/var/mobile/test.txt", max_size_mb=5.0)

    def test_max_size_mb_at_limit(self):
        model = FileGetInput(path="/var/mobile/test.txt", max_size_mb=3.0)
        assert model.max_size_mb == 3.0

    def test_negative_offset(self):
        with pytest.raises(ValidationError):
            FileGetInput(path="/var/mobile/test.txt", offset=-1)

    def test_negative_length(self):
        with pytest.raises(ValidationError):
            FileGetInput(path="/var/mobile/test.txt", length=-1)

    def test_serialization_to_dict(self):
        model = FileGetInput(path="/var/mobile/test.txt", max_size_mb=2.0)
        data = model.model_dump()
        assert data["path"] == "/var/mobile/test.txt"
        assert data["max_size_mb"] == 2.0

    def test_extra_fields_forbidden(self):
        data = {"path": "/var/mobile/test.txt", "extra_field": "value"}
        with pytest.raises(ValidationError):
            FileGetInput(**data)


class TestFilePutInput:
    """Tests for FilePutInput model."""

    def test_create_with_valid_data(self):
        model = FilePutInput(path="/var/mobile/test.txt", data="SGVsbG8gV29ybGQ=")
        assert model.path == "/var/mobile/test.txt"
        assert model.data == "SGVsbG8gV29ybGQ="
        assert model.encoding == FileEncoding.BASE64
        assert model.permissions == "644"

    def test_create_with_custom_permissions(self):
        model = FilePutInput(
            path="/var/mobile/test.txt",
            data="SGVsbG8gV29ybGQ=",
            permissions="755",
        )
        assert model.permissions == "755"

    def test_invalid_permissions_format_abc(self):
        with pytest.raises(ValidationError):
            FilePutInput(path="/var/mobile/test.txt", data="test", permissions="abc")

    def test_invalid_permissions_format_7777(self):
        with pytest.raises(ValidationError):
            FilePutInput(path="/var/mobile/test.txt", data="test", permissions="7777")

    def test_invalid_permissions_format_rwx(self):
        with pytest.raises(ValidationError):
            FilePutInput(path="/var/mobile/test.txt", data="test", permissions="rwx")

    def test_valid_permissions_600(self):
        model = FilePutInput(
            path="/var/mobile/test.txt",
            data="test",
            permissions="600",
        )
        assert model.permissions == "600"

    def test_valid_permissions_777(self):
        model = FilePutInput(
            path="/var/mobile/test.txt",
            data="test",
            permissions="777",
        )
        assert model.permissions == "777"

    def test_serialization_to_dict(self):
        model = FilePutInput(path="/var/mobile/test.txt", data="SGVsbG8gV29ybGQ=")
        data = model.model_dump()
        assert data["path"] == "/var/mobile/test.txt"
        assert data["data"] == "SGVsbG8gV29ybGQ="

    def test_extra_fields_forbidden(self):
        data = {
            "path": "/var/mobile/test.txt",
            "data": "test",
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FilePutInput(**data)


class TestFileMkdirInput:
    """Tests for FileMkdirInput model."""

    def test_create_with_valid_data(self):
        model = FileMkdirInput(path="/var/mobile/newdir")
        assert model.path == "/var/mobile/newdir"
        assert model.parents is False
        assert model.exist_ok is False

    def test_create_with_parents_true(self):
        model = FileMkdirInput(path="/var/mobile/newdir", parents=True)
        assert model.parents is True

    def test_create_with_exist_ok_true(self):
        model = FileMkdirInput(path="/var/mobile/newdir", exist_ok=True)
        assert model.exist_ok is True

    def test_serialization_to_dict(self):
        model = FileMkdirInput(path="/var/mobile/newdir", parents=True, exist_ok=True)
        data = model.model_dump()
        assert data["path"] == "/var/mobile/newdir"
        assert data["parents"] is True
        assert data["exist_ok"] is True

    def test_extra_fields_forbidden(self):
        data = {"path": "/var/mobile/newdir", "extra_field": "value"}
        with pytest.raises(ValidationError):
            FileMkdirInput(**data)


class TestFileDeletePreviewInput:
    """Tests for FileDeletePreviewInput model."""

    def test_create_with_valid_data(self):
        model = FileDeletePreviewInput(path="/var/mobile/test.txt")
        assert model.path == "/var/mobile/test.txt"

    def test_serialization_to_dict(self):
        model = FileDeletePreviewInput(path="/var/mobile/test.txt")
        data = model.model_dump()
        assert data["path"] == "/var/mobile/test.txt"

    def test_extra_fields_forbidden(self):
        data = {"path": "/var/mobile/test.txt", "extra_field": "value"}
        with pytest.raises(ValidationError):
            FileDeletePreviewInput(**data)


class TestFileDeleteConfirmInput:
    """Tests for FileDeleteConfirmInput model."""

    def test_create_with_valid_data(self):
        model = FileDeleteConfirmInput(
            path="/var/mobile/test.txt",
            preview_token="token123",
        )
        assert model.path == "/var/mobile/test.txt"
        assert model.preview_token == "token123"
        assert model.signature is None
        assert model.confirm is True

    def test_create_with_signature(self):
        model = FileDeleteConfirmInput(
            path="/var/mobile/test.txt",
            preview_token="token123",
            signature="abc123",
        )
        assert model.signature == "abc123"

    def test_create_with_confirm_false(self):
        model = FileDeleteConfirmInput(
            path="/var/mobile/test.txt",
            preview_token="token123",
            confirm=False,
        )
        assert model.confirm is False

    def test_serialization_to_dict(self):
        model = FileDeleteConfirmInput(
            path="/var/mobile/test.txt",
            preview_token="token123",
            signature="abc123",
        )
        data = model.model_dump()
        assert data["path"] == "/var/mobile/test.txt"
        assert data["preview_token"] == "token123"
        assert data["signature"] == "abc123"

    def test_extra_fields_forbidden(self):
        data = {
            "path": "/var/mobile/test.txt",
            "preview_token": "token123",
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileDeleteConfirmInput(**data)


class TestFileRenamePreviewInput:
    """Tests for FileRenamePreviewInput model."""

    def test_create_with_valid_data(self):
        model = FileRenamePreviewInput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
        )
        assert model.old_path == "/var/mobile/old.txt"
        assert model.new_path == "/var/mobile/new.txt"

    def test_serialization_to_dict(self):
        model = FileRenamePreviewInput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
        )
        data = model.model_dump()
        assert data["old_path"] == "/var/mobile/old.txt"
        assert data["new_path"] == "/var/mobile/new.txt"

    def test_extra_fields_forbidden(self):
        data = {
            "old_path": "/var/mobile/old.txt",
            "new_path": "/var/mobile/new.txt",
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileRenamePreviewInput(**data)


class TestFileRenameConfirmInput:
    """Tests for FileRenameConfirmInput model."""

    def test_create_with_valid_data(self):
        model = FileRenameConfirmInput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            preview_token="token123",
        )
        assert model.old_path == "/var/mobile/old.txt"
        assert model.new_path == "/var/mobile/new.txt"
        assert model.preview_token == "token123"
        assert model.signature is None
        assert model.confirm is True

    def test_create_with_signature(self):
        model = FileRenameConfirmInput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            preview_token="token123",
            signature="abc123",
        )
        assert model.signature == "abc123"

    def test_serialization_to_dict(self):
        model = FileRenameConfirmInput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            preview_token="token123",
        )
        data = model.model_dump()
        assert data["old_path"] == "/var/mobile/old.txt"
        assert data["new_path"] == "/var/mobile/new.txt"
        assert data["preview_token"] == "token123"

    def test_extra_fields_forbidden(self):
        data = {
            "old_path": "/var/mobile/old.txt",
            "new_path": "/var/mobile/new.txt",
            "preview_token": "token123",
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileRenameConfirmInput(**data)


class TestScreenshotMetadataInput:
    """Tests for ScreenshotMetadataInput model."""

    def test_create_with_valid_data(self):
        model = ScreenshotMetadataInput(path="/var/mobile/screenshot.png")
        assert model.path == "/var/mobile/screenshot.png"
        assert model.follow_symlinks is False

    def test_create_with_follow_symlinks_true(self):
        model = ScreenshotMetadataInput(
            path="/var/mobile/screenshot.png",
            follow_symlinks=True,
        )
        assert model.follow_symlinks is True

    def test_serialization_to_dict(self):
        model = ScreenshotMetadataInput(path="/var/mobile/screenshot.png")
        data = model.model_dump()
        assert data["path"] == "/var/mobile/screenshot.png"

    def test_extra_fields_forbidden(self):
        data = {"path": "/var/mobile/screenshot.png", "extra_field": "value"}
        with pytest.raises(ValidationError):
            ScreenshotMetadataInput(**data)


class TestFileInfo:
    """Tests for FileInfo output model."""

    def test_create_with_valid_data(self):
        now = datetime.now()
        model = FileInfo(
            name="test.txt",
            path="/var/mobile/test.txt",
            type=FileType.FILE,
            size=1024,
            modified=now,
        )
        assert model.name == "test.txt"
        assert model.path == "/var/mobile/test.txt"
        assert model.type == FileType.FILE
        assert model.size == 1024
        assert model.modified == now

    def test_create_with_directory_type(self):
        model = FileInfo(
            name="mydir",
            path="/var/mobile/mydir",
            type=FileType.DIRECTORY,
            size=0,
            modified=None,
        )
        assert model.type == FileType.DIRECTORY
        assert model.modified is None

    def test_serialization_to_dict(self):
        now = datetime.now()
        model = FileInfo(
            name="test.txt",
            path="/var/mobile/test.txt",
            type=FileType.FILE,
            size=1024,
            modified=now,
        )
        data = model.model_dump()
        assert data["name"] == "test.txt"
        assert data["type"] == FileType.FILE

    def test_extra_fields_forbidden(self):
        data = {
            "name": "test.txt",
            "path": "/var/mobile/test.txt",
            "type": FileType.FILE,
            "size": 1024,
            "modified": None,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileInfo(**data)


class TestFileListOutput:
    """Tests for FileListOutput model."""

    def test_create_with_valid_data(self):
        file1 = FileInfo(
            name="test.txt",
            path="/var/mobile/test.txt",
            type=FileType.FILE,
            size=1024,
            modified=None,
        )
        file2 = FileInfo(
            name="mydir",
            path="/var/mobile/mydir",
            type=FileType.DIRECTORY,
            size=0,
            modified=None,
        )
        model = FileListOutput(entries=[file1, file2], path="/var/mobile")
        assert len(model.entries) == 2
        assert model.path == "/var/mobile"

    def test_create_with_empty_entries(self):
        model = FileListOutput(entries=[], path="/var/mobile/empty")
        assert len(model.entries) == 0

    def test_serialization_to_dict(self):
        file1 = FileInfo(
            name="test.txt",
            path="/var/mobile/test.txt",
            type=FileType.FILE,
            size=1024,
            modified=None,
        )
        model = FileListOutput(entries=[file1], path="/var/mobile")
        data = model.model_dump()
        assert len(data["entries"]) == 1
        assert data["path"] == "/var/mobile"

    def test_extra_fields_forbidden(self):
        file1 = FileInfo(
            name="test.txt",
            path="/var/mobile/test.txt",
            type=FileType.FILE,
            size=1024,
            modified=None,
        )
        data = {
            "entries": [file1.model_dump()],
            "path": "/var/mobile",
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileListOutput(**data)


class TestFileMetadata:
    """Tests for FileMetadata model."""

    def test_create_with_valid_data(self):
        now = datetime.now()
        model = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=now,
            mime_type="text/plain",
            truncated=False,
        )
        assert model.name == "test.txt"
        assert model.path == "/var/mobile/test.txt"
        assert model.size == 1024
        assert model.is_dir is False
        assert model.mtime == now
        assert model.mime_type == "text/plain"
        assert model.truncated is False

    def test_create_with_directory(self):
        now = datetime.now()
        model = FileMetadata(
            name="mydir",
            path="/var/mobile/mydir",
            size=4096,
            is_dir=True,
            mtime=now,
            mime_type=None,
        )
        assert model.is_dir is True
        assert model.mime_type is None

    def test_serialization_to_dict(self):
        now = datetime.now()
        model = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=now,
        )
        data = model.model_dump()
        assert data["name"] == "test.txt"
        assert data["size"] == 1024

    def test_extra_fields_forbidden(self):
        now = datetime.now()
        data = {
            "name": "test.txt",
            "path": "/var/mobile/test.txt",
            "size": 1024,
            "is_dir": False,
            "mtime": now,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileMetadata(**data)


class TestFileGetOutput:
    """Tests for FileGetOutput model."""

    def test_create_with_valid_data(self):
        metadata = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=datetime.now(),
        )
        model = FileGetOutput(
            metadata=metadata,
            data="SGVsbG8gV29ybGQ=",
            encoding=FileEncoding.BASE64,
            size=1024,
        )
        assert model.metadata.name == "test.txt"
        assert model.data == "SGVsbG8gV29ybGQ="
        assert model.encoding == FileEncoding.BASE64
        assert model.size == 1024
        assert model.size_warning is None
        assert model.chunk_info is None

    def test_create_with_size_warning(self):
        metadata = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=datetime.now(),
        )
        model = FileGetOutput(
            metadata=metadata,
            data="SGVsbG8gV29ybGQ=",
            encoding=FileEncoding.BASE64,
            size=1024,
            size_warning="File was truncated",
        )
        assert model.size_warning == "File was truncated"

    def test_create_with_chunk_info(self):
        metadata = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=datetime.now(),
        )
        chunk_info = {"offset": 0, "length": 1024, "total": 2048}
        model = FileGetOutput(
            metadata=metadata,
            data="SGVsbG8gV29ybGQ=",
            encoding=FileEncoding.BASE64,
            size=1024,
            chunk_info=chunk_info,
        )
        assert model.chunk_info == chunk_info

    def test_serialization_to_dict(self):
        metadata = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=datetime.now(),
        )
        model = FileGetOutput(
            metadata=metadata,
            data="SGVsbG8gV29ybGQ=",
            encoding=FileEncoding.BASE64,
            size=1024,
        )
        data = model.model_dump()
        assert data["encoding"] == FileEncoding.BASE64
        assert data["size"] == 1024

    def test_extra_fields_forbidden(self):
        metadata = FileMetadata(
            name="test.txt",
            path="/var/mobile/test.txt",
            size=1024,
            is_dir=False,
            mtime=datetime.now(),
        )
        data = {
            "metadata": metadata.model_dump(),
            "data": "SGVsbG8gV29ybGQ=",
            "encoding": FileEncoding.BASE64,
            "size": 1024,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileGetOutput(**data)


class TestFilePutPreviewOutput:
    """Tests for FilePutPreviewOutput model."""

    def test_create_with_valid_data(self):
        expires = datetime.now()
        model = FilePutPreviewOutput(
            preview_token="token123",
            path="/var/mobile/test.txt",
            size=1024,
            would_overwrite=False,
            available_space=1000000,
            expires_at=expires,
        )
        assert model.preview_token == "token123"
        assert model.path == "/var/mobile/test.txt"
        assert model.size == 1024
        assert model.would_overwrite is False
        assert model.available_space == 1000000
        assert model.expires_at == expires

    def test_create_with_would_overwrite_true(self):
        expires = datetime.now()
        model = FilePutPreviewOutput(
            preview_token="token123",
            path="/var/mobile/test.txt",
            size=1024,
            would_overwrite=True,
            available_space=None,
            expires_at=expires,
        )
        assert model.would_overwrite is True
        assert model.available_space is None

    def test_serialization_to_dict(self):
        expires = datetime.now()
        model = FilePutPreviewOutput(
            preview_token="token123",
            path="/var/mobile/test.txt",
            size=1024,
            would_overwrite=False,
            available_space=1000000,
            expires_at=expires,
        )
        data = model.model_dump()
        assert data["preview_token"] == "token123"
        assert data["would_overwrite"] is False

    def test_extra_fields_forbidden(self):
        expires = datetime.now()
        data = {
            "preview_token": "token123",
            "path": "/var/mobile/test.txt",
            "size": 1024,
            "would_overwrite": False,
            "available_space": 1000000,
            "expires_at": expires,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FilePutPreviewOutput(**data)


class TestFilePutOutput:
    """Tests for FilePutOutput model."""

    def test_create_with_valid_data(self):
        model = FilePutOutput(path="/var/mobile/test.txt", size=1024)
        assert model.path == "/var/mobile/test.txt"
        assert model.size == 1024
        assert model.success is True

    def test_create_with_success_false(self):
        model = FilePutOutput(path="/var/mobile/test.txt", size=0, success=False)
        assert model.success is False

    def test_serialization_to_dict(self):
        model = FilePutOutput(path="/var/mobile/test.txt", size=1024)
        data = model.model_dump()
        assert data["path"] == "/var/mobile/test.txt"
        assert data["success"] is True

    def test_extra_fields_forbidden(self):
        data = {
            "path": "/var/mobile/test.txt",
            "size": 1024,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FilePutOutput(**data)


class TestFileDeletePreviewOutput:
    """Tests for FileDeletePreviewOutput model."""

    def test_create_with_valid_data(self):
        expires = datetime.now()
        model = FileDeletePreviewOutput(
            preview_token="token123",
            path="/var/mobile/testdir",
            would_delete=[
                "/var/mobile/testdir/file1.txt",
                "/var/mobile/testdir/file2.txt",
            ],
            total_size=2048,
            expires_at=expires,
        )
        assert model.preview_token == "token123"
        assert model.path == "/var/mobile/testdir"
        assert len(model.would_delete) == 2
        assert model.total_size == 2048
        assert model.expires_at == expires

    def test_serialization_to_dict(self):
        expires = datetime.now()
        model = FileDeletePreviewOutput(
            preview_token="token123",
            path="/var/mobile/testdir",
            would_delete=["/var/mobile/testdir/file1.txt"],
            total_size=1024,
            expires_at=expires,
        )
        data = model.model_dump()
        assert data["preview_token"] == "token123"
        assert len(data["would_delete"]) == 1

    def test_extra_fields_forbidden(self):
        expires = datetime.now()
        data = {
            "preview_token": "token123",
            "path": "/var/mobile/testdir",
            "would_delete": [],
            "total_size": 0,
            "expires_at": expires,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileDeletePreviewOutput(**data)


class TestFileDeleteConfirmOutput:
    """Tests for FileDeleteConfirmOutput model."""

    def test_create_with_valid_data(self):
        model = FileDeleteConfirmOutput(
            path="/var/mobile/test.txt",
            deleted_count=3,
            freed_size=2048,
        )
        assert model.path == "/var/mobile/test.txt"
        assert model.deleted_count == 3
        assert model.freed_size == 2048
        assert model.success is True

    def test_create_with_success_false(self):
        model = FileDeleteConfirmOutput(
            path="/var/mobile/test.txt",
            deleted_count=0,
            freed_size=0,
            success=False,
        )
        assert model.success is False

    def test_serialization_to_dict(self):
        model = FileDeleteConfirmOutput(
            path="/var/mobile/test.txt",
            deleted_count=3,
            freed_size=2048,
        )
        data = model.model_dump()
        assert data["deleted_count"] == 3
        assert data["freed_size"] == 2048

    def test_extra_fields_forbidden(self):
        data = {
            "path": "/var/mobile/test.txt",
            "deleted_count": 3,
            "freed_size": 2048,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileDeleteConfirmOutput(**data)


class TestFileRenamePreviewOutput:
    """Tests for FileRenamePreviewOutput model."""

    def test_create_with_valid_data(self):
        expires = datetime.now()
        model = FileRenamePreviewOutput(
            preview_token="token123",
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            would_overwrite=False,
            expires_at=expires,
        )
        assert model.preview_token == "token123"
        assert model.old_path == "/var/mobile/old.txt"
        assert model.new_path == "/var/mobile/new.txt"
        assert model.would_overwrite is False
        assert model.expires_at == expires

    def test_create_with_would_overwrite_true(self):
        expires = datetime.now()
        model = FileRenamePreviewOutput(
            preview_token="token123",
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            would_overwrite=True,
            expires_at=expires,
        )
        assert model.would_overwrite is True

    def test_serialization_to_dict(self):
        expires = datetime.now()
        model = FileRenamePreviewOutput(
            preview_token="token123",
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            would_overwrite=False,
            expires_at=expires,
        )
        data = model.model_dump()
        assert data["old_path"] == "/var/mobile/old.txt"
        assert data["new_path"] == "/var/mobile/new.txt"

    def test_extra_fields_forbidden(self):
        expires = datetime.now()
        data = {
            "preview_token": "token123",
            "old_path": "/var/mobile/old.txt",
            "new_path": "/var/mobile/new.txt",
            "would_overwrite": False,
            "expires_at": expires,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileRenamePreviewOutput(**data)


class TestFileRenameConfirmOutput:
    """Tests for FileRenameConfirmOutput model."""

    def test_create_with_valid_data(self):
        model = FileRenameConfirmOutput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
        )
        assert model.old_path == "/var/mobile/old.txt"
        assert model.new_path == "/var/mobile/new.txt"
        assert model.success is True

    def test_create_with_success_false(self):
        model = FileRenameConfirmOutput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
            success=False,
        )
        assert model.success is False

    def test_serialization_to_dict(self):
        model = FileRenameConfirmOutput(
            old_path="/var/mobile/old.txt",
            new_path="/var/mobile/new.txt",
        )
        data = model.model_dump()
        assert data["old_path"] == "/var/mobile/old.txt"
        assert data["new_path"] == "/var/mobile/new.txt"

    def test_extra_fields_forbidden(self):
        data = {
            "old_path": "/var/mobile/old.txt",
            "new_path": "/var/mobile/new.txt",
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileRenameConfirmOutput(**data)


class TestFileMkdirOutput:
    """Tests for FileMkdirOutput model."""

    def test_create_with_valid_data(self):
        model = FileMkdirOutput(path="/var/mobile/newdir", created=True)
        assert model.path == "/var/mobile/newdir"
        assert model.created is True
        assert model.success is True

    def test_create_with_created_false(self):
        model = FileMkdirOutput(path="/var/mobile/newdir", created=False)
        assert model.created is False

    def test_create_with_success_false(self):
        model = FileMkdirOutput(path="/var/mobile/newdir", created=False, success=False)
        assert model.success is False

    def test_serialization_to_dict(self):
        model = FileMkdirOutput(path="/var/mobile/newdir", created=True)
        data = model.model_dump()
        assert data["path"] == "/var/mobile/newdir"
        assert data["created"] is True

    def test_extra_fields_forbidden(self):
        data = {
            "path": "/var/mobile/newdir",
            "created": True,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            FileMkdirOutput(**data)


class TestScreenshotMetadataOutput:
    """Tests for ScreenshotMetadataOutput model."""

    def test_create_with_valid_data(self):
        created = datetime.now()
        model = ScreenshotMetadataOutput(
            path="/var/mobile/screenshot.png",
            width=1920,
            height=1080,
            format="PNG",
            size=102400,
            created=created,
        )
        assert model.path == "/var/mobile/screenshot.png"
        assert model.width == 1920
        assert model.height == 1080
        assert model.format == "PNG"
        assert model.size == 102400
        assert model.created == created

    def test_create_with_created_none(self):
        model = ScreenshotMetadataOutput(
            path="/var/mobile/screenshot.png",
            width=1920,
            height=1080,
            format="PNG",
            size=102400,
            created=None,
        )
        assert model.created is None

    def test_serialization_to_dict(self):
        created = datetime.now()
        model = ScreenshotMetadataOutput(
            path="/var/mobile/screenshot.png",
            width=1920,
            height=1080,
            format="PNG",
            size=102400,
            created=created,
        )
        data = model.model_dump()
        assert data["width"] == 1920
        assert data["height"] == 1080
        assert data["format"] == "PNG"

    def test_extra_fields_forbidden(self):
        created = datetime.now()
        data = {
            "path": "/var/mobile/screenshot.png",
            "width": 1920,
            "height": 1080,
            "format": "PNG",
            "size": 102400,
            "created": created,
            "extra_field": "value",
        }
        with pytest.raises(ValidationError):
            ScreenshotMetadataOutput(**data)


class TestModelDeserialization:
    """Tests for JSON deserialization of all models."""

    def test_file_list_input_from_json(self):
        json_str = '{"path": "/var/mobile/test", "recursive": true}'
        model = FileListInput.model_validate_json(json_str)
        assert model.path == "/var/mobile/test"
        assert model.recursive is True

    def test_file_get_input_from_json(self):
        json_str = '{"path": "/var/mobile/test.txt", "max_size_mb": 2.0}'
        model = FileGetInput.model_validate_json(json_str)
        assert model.max_size_mb == 2.0

    def test_file_put_input_from_json(self):
        json_str = (
            '{"path": "/var/mobile/test.txt", "data": "SGVsbG8=", "permissions": "755"}'
        )
        model = FilePutInput.model_validate_json(json_str)
        assert model.permissions == "755"

    def test_file_info_from_json(self):
        json_str = '{"name": "test.txt", "path": "/var/mobile/test.txt", "type": "file", "size": 1024, "modified": null}'
        model = FileInfo.model_validate_json(json_str)
        assert model.name == "test.txt"
        assert model.type == FileType.FILE

    def test_file_list_output_from_json(self):
        json_str = '{"entries": [], "path": "/var/mobile"}'
        model = FileListOutput.model_validate_json(json_str)
        assert model.path == "/var/mobile"
        assert len(model.entries) == 0
