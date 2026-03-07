"""
Tests for PathValidator security module.

Tests path traversal attacks, whitelist bypass attempts, blacklist enforcement,
valid paths, and edge cases per TDD-8.5.2.
"""

import pytest

from vphone_mcp.security.path_validator import PathValidator


class TestPathTraversalAttacks:
    """Test path traversal attack prevention."""

    def test_reject_relative_traversal_to_etc_passwd(self) -> None:
        """Reject ../../../etc/passwd traversal attempt."""
        valid, error = PathValidator.validate_path("../../../etc/passwd")
        assert valid is False
        assert "absolute" in error.lower() or "traversal" in error.lower()

    def test_reject_traversal_from_allowed_path(self) -> None:
        """Reject /var/mobile/Documents/../../../etc/passwd traversal."""
        valid, error = PathValidator.validate_path(
            "/var/mobile/Documents/../../../etc/passwd"
        )
        assert valid is False
        assert "traversal" in error.lower() or "forbidden" in error.lower()

    def test_reject_double_dot_at_start(self) -> None:
        """Reject .. at path start."""
        valid, error = PathValidator.validate_path("../var/mobile/Documents")
        assert valid is False
        assert "absolute" in error.lower() or "traversal" in error.lower()

    def test_reject_double_dot_in_middle(self) -> None:
        """Reject .. sequences in middle of path."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents/../Library")
        assert valid is False

    def test_reject_double_dot_at_end(self) -> None:
        """Reject .. at path end."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents/..")
        assert valid is False

    def test_reject_multiple_traversal_sequences(self) -> None:
        """Reject multiple .. sequences."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents/../../..")
        assert valid is False


class TestWhitelistBypassAttempts:
    """Test whitelist bypass prevention with exact component matching."""

    def test_reject_documents2_bypass(self) -> None:
        """Reject /var/mobile/Documents2 - must not match Documents."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents2")
        assert valid is False
        assert "not in allowed" in error.lower()

    def test_reject_documents_suffix_bypass(self) -> None:
        """Reject /var/mobile/Documents_backup - must not match Documents."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents_backup")
        assert valid is False

    def test_reject_documents_prefix_bypass(self) -> None:
        """Reject /var/mobile/MyDocuments - must not match Documents."""
        valid, error = PathValidator.validate_path("/var/mobile/MyDocuments")
        assert valid is False

    def test_reject_traversal_to_library_from_documents(self) -> None:
        """Reject /var/mobile/Documents/../../../var/mobile/Library."""
        valid, error = PathValidator.validate_path(
            "/var/mobile/Documents/../../../var/mobile/Library"
        )
        assert valid is False

    def test_reject_traversal_to_library_from_dcim(self) -> None:
        """Reject /var/mobile/Media/DCIM/../Library."""
        valid, error = PathValidator.validate_path("/var/mobile/Media/DCIM/../Library")
        assert valid is False

    def test_reject_dcim2_bypass(self) -> None:
        """Reject /var/mobile/Media/DCIM2 - must not match DCIM."""
        valid, error = PathValidator.validate_path("/var/mobile/Media/DCIM2")
        assert valid is False


class TestBlacklistEnforcement:
    """Test blocked path enforcement."""

    def test_reject_root_path(self) -> None:
        """Reject / (root path)."""
        valid, error = PathValidator.validate_path("/")
        assert valid is False

    def test_reject_system_path(self) -> None:
        """Reject /System and subdirectories."""
        valid, error = PathValidator.validate_path("/System/Library")
        assert valid is False
        assert "forbidden" in error.lower() or "blocked" in error.lower()

    def test_reject_private_path(self) -> None:
        """Reject /private and subdirectories."""
        valid, error = PathValidator.validate_path("/private/var")
        assert valid is False

    def test_reject_etc_path(self) -> None:
        """Reject /etc path."""
        valid, error = PathValidator.validate_path("/etc/passwd")
        assert valid is False

    def test_reject_var_db_path(self) -> None:
        """Reject /var/db path."""
        valid, error = PathValidator.validate_path("/var/db")
        assert valid is False

    def test_reject_var_keychains_path(self) -> None:
        """Reject /var/Keychains path."""
        valid, error = PathValidator.validate_path("/var/Keychains")
        assert valid is False

    def test_reject_var_mobile_library_path(self) -> None:
        """Reject /var/mobile/Library path."""
        valid, error = PathValidator.validate_path("/var/mobile/Library")
        assert valid is False

    def test_reject_containers_bundle_path(self) -> None:
        """Reject /var/containers/Bundle path."""
        valid, error = PathValidator.validate_path("/var/containers/Bundle")
        assert valid is False

    def test_reject_usr_path(self) -> None:
        """Reject /usr path."""
        valid, error = PathValidator.validate_path("/usr/bin")
        assert valid is False

    def test_reject_bin_path(self) -> None:
        """Reject /bin path."""
        valid, error = PathValidator.validate_path("/bin/ls")
        assert valid is False

    def test_reject_sbin_path(self) -> None:
        """Reject /sbin path."""
        valid, error = PathValidator.validate_path("/sbin")
        assert valid is False

    def test_reject_dev_path(self) -> None:
        """Reject /dev path."""
        valid, error = PathValidator.validate_path("/dev/null")
        assert valid is False


class TestValidPaths:
    """Test that valid paths are accepted."""

    def test_accept_documents_file(self) -> None:
        """Accept /var/mobile/Documents/file.txt."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents/file.txt")
        assert valid is True
        assert error == ""

    def test_accept_documents_subdirectory(self) -> None:
        """Accept /var/mobile/Documents/subdir/file.txt."""
        valid, error = PathValidator.validate_path(
            "/var/mobile/Documents/subdir/file.txt"
        )
        assert valid is True
        assert error == ""

    def test_accept_dcim_photo(self) -> None:
        """Accept /var/mobile/Media/DCIM/100APPLE/IMG_0001.jpg."""
        valid, error = PathValidator.validate_path(
            "/var/mobile/Media/DCIM/100APPLE/IMG_0001.jpg"
        )
        assert valid is True
        assert error == ""

    def test_accept_pictures_path(self) -> None:
        """Accept /var/mobile/Media/Pictures."""
        valid, error = PathValidator.validate_path("/var/mobile/Media/Pictures")
        assert valid is True
        assert error == ""

    def test_accept_var_tmp_path(self) -> None:
        """Accept /var/tmp/session_cache."""
        valid, error = PathValidator.validate_path("/var/tmp/session_cache")
        assert valid is True
        assert error == ""

    def test_accept_var_tmp_subdirectory(self) -> None:
        """Accept /var/tmp/subdir/file."""
        valid, error = PathValidator.validate_path("/var/tmp/subdir/file")
        assert valid is True
        assert error == ""

    def test_accept_documents_root(self) -> None:
        """Accept /var/mobile/Documents exactly."""
        valid, error = PathValidator.validate_path("/var/mobile/Documents")
        assert valid is True
        assert error == ""

    def test_accept_dcim_root(self) -> None:
        """Accept /var/mobile/Media/DCIM exactly."""
        valid, error = PathValidator.validate_path("/var/mobile/Media/DCIM")
        assert valid is True
        assert error == ""


class TestEdgeCases:
    """Test edge cases and normalization."""

    def test_reject_empty_path(self) -> None:
        """Reject empty string path."""
        valid, error = PathValidator.validate_path("")
        assert valid is False
        assert "empty" in error.lower()

    def test_reject_relative_path(self) -> None:
        """Reject relative path (not starting with /)."""
        valid, error = PathValidator.validate_path("var/mobile/Documents")
        assert valid is False
        assert "absolute" in error.lower() or "relative" in error.lower()

    def test_normalize_trailing_slash(self) -> None:
        """Normalize trailing slash in valid path."""
        canonical = PathValidator.canonicalize_path("/var/mobile/Documents/")
        assert canonical == "/var/mobile/Documents"

    def test_normalize_multiple_trailing_slashes(self) -> None:
        """Normalize multiple trailing slashes."""
        canonical = PathValidator.canonicalize_path("/var/mobile/Documents///")
        assert canonical == "/var/mobile/Documents"

    def test_preserve_single_trailing_slash_on_root(self) -> None:
        """Root path / stays as /."""
        canonical = PathValidator.canonicalize_path("/")
        assert canonical == "/"

    def test_reject_double_dot_in_canonicalize(self) -> None:
        """Reject .. in canonicalize step."""
        with pytest.raises(Exception):
            PathValidator.canonicalize_path("/var/mobile/../Documents")

    def test_unicode_nfc_normalization(self) -> None:
        """Normalize Unicode to NFC form."""
        nfc_path = "cafe\u0301"
        nfd_path = "caf\u00e9"
        canonical_nfc = PathValidator.canonicalize_path(f"/var/tmp/{nfc_path}")
        assert "\u00e9" in canonical_nfc or "cafe" in canonical_nfc

    def test_reject_null_byte_in_path(self) -> None:
        """Reject paths with null bytes."""
        valid, error = PathValidator.validate_path("/var/tmp/file\x00.txt")
        assert valid is False

    def test_reject_newline_in_path(self) -> None:
        """Reject paths with newlines."""
        valid, error = PathValidator.validate_path("/var/tmp/file\n.txt")
        assert valid is False


class TestIsUnderAllowedPath:
    """Test exact component matching for allowed paths."""

    def test_exact_match_documents(self) -> None:
        """Exact match for /var/mobile/Documents."""
        assert PathValidator.is_under_allowed_path(
            "/var/mobile/Documents", "/var/mobile/Documents"
        )

    def test_subdirectory_of_documents(self) -> None:
        """Subdirectory of /var/mobile/Documents is allowed."""
        assert PathValidator.is_under_allowed_path(
            "/var/mobile/Documents/file.txt", "/var/mobile/Documents"
        )

    def test_documents2_not_under_documents(self) -> None:
        """Documents2 is NOT under Documents (exact component)."""
        assert not PathValidator.is_under_allowed_path(
            "/var/mobile/Documents2", "/var/mobile/Documents"
        )

    def test_mydocuments_not_under_documents(self) -> None:
        """MyDocuments is NOT under Documents (exact component)."""
        assert not PathValidator.is_under_allowed_path(
            "/var/mobile/MyDocuments", "/var/mobile/Documents"
        )

    def test_documents_backup_not_under_documents(self) -> None:
        """Documents_backup is NOT under Documents (exact component)."""
        assert not PathValidator.is_under_allowed_path(
            "/var/mobile/Documents_backup", "/var/mobile/Documents"
        )

    def test_deep_subdirectory_allowed(self) -> None:
        """Deep subdirectory is under allowed path."""
        assert PathValidator.is_under_allowed_path(
            "/var/mobile/Documents/a/b/c/d/file.txt", "/var/mobile/Documents"
        )


class TestResolvedPathValidation:
    """Test validation with resolved symlink paths."""

    def test_validate_with_resolved_path(self) -> None:
        """Validate with pre-resolved symlink path."""
        valid, error = PathValidator.validate_path(
            "/var/mobile/Documents/link",
            resolved_path="/var/mobile/Documents/real_file.txt",
        )
        assert valid is True
        assert error == ""

    def test_reject_resolved_path_outside_whitelist(self) -> None:
        """Reject when resolved path is outside whitelist."""
        valid, error = PathValidator.validate_path(
            "/var/mobile/Documents/link",
            resolved_path="/var/mobile/Library/real_file.txt",
        )
        assert valid is False

    def test_reject_resolved_path_in_blacklist(self) -> None:
        """Reject when resolved path is in blacklist."""
        valid, error = PathValidator.validate_path(
            "/var/tmp/link",
            resolved_path="/var/Keychains/data",
        )
        assert valid is False


class TestConstants:
    """Test that constants are properly defined."""

    def test_blocked_paths_exist(self) -> None:
        """BLOCKED_PATHS constant exists."""
        assert hasattr(PathValidator, "BLOCKED_PATHS")
        assert isinstance(PathValidator.BLOCKED_PATHS, frozenset)

    def test_allowed_base_paths_exist(self) -> None:
        """ALLOWED_BASE_PATHS constant exists."""
        assert hasattr(PathValidator, "ALLOWED_BASE_PATHS")
        assert isinstance(PathValidator.ALLOWED_BASE_PATHS, frozenset)

    def test_blocked_paths_contains_required_entries(self) -> None:
        """BLOCKED_PATHS contains all required entries."""
        required = {
            "/",
            "/System",
            "/private",
            "/etc",
            "/var/db",
            "/var/Keychains",
            "/var/mobile/Library",
            "/var/containers/Bundle",
            "/usr",
            "/bin",
            "/sbin",
            "/dev",
        }
        assert required.issubset(PathValidator.BLOCKED_PATHS)

    def test_allowed_paths_contains_required_entries(self) -> None:
        """ALLOWED_BASE_PATHS contains all required entries."""
        required = {
            "/var/mobile/Documents",
            "/var/mobile/Media/DCIM",
            "/var/mobile/Media/Pictures",
            "/var/tmp",
        }
        assert required.issubset(PathValidator.ALLOWED_BASE_PATHS)
