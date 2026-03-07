"""
Path Validator for File System Security.

Validates file paths to prevent traversal attacks, symlink escapes,
and whitelist/blacklist bypasses per TDD-8.5.2.

Validation Order (CRITICAL):
1. Normalize and Canonicalize: Convert to Unicode NFC, strip trailing slashes, reject ..
2. Resolve Symlinks: MUST occur on guest side (vphoned)
3. Path Traversal Check: Detect .. sequences in resolved path
4. Whitelist Check: Exact component matching
5. Blacklist Check: Verify path is not in blocked areas
"""

import unicodedata
from typing import Final

from vphone_mcp.errors.exceptions import PathSecurityError


class PathValidator:
    """Validates file paths for security with correct order."""

    BLOCKED_PATHS: Final[frozenset[str]] = frozenset(
        {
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
    )

    ALLOWED_BASE_PATHS: Final[frozenset[str]] = frozenset(
        {
            "/var/mobile/Documents",
            "/var/mobile/Media/DCIM",
            "/var/mobile/Media/Pictures",
            "/var/tmp",
        }
    )

    @staticmethod
    def canonicalize_path(path: str) -> str:
        """
        Canonicalize: absolute check, NFC normalize, strip trailing /, reject ..

        Args:
            path: The path to canonicalize.

        Returns:
            The canonicalized path.

        Raises:
            PathSecurityError: If path is not absolute or contains ..
        """
        if not path:
            raise PathSecurityError("Path cannot be empty")

        if "\x00" in path:
            raise PathSecurityError("Path contains null byte")

        if "\n" in path or "\r" in path:
            raise PathSecurityError("Path contains newline character")

        if not path.startswith("/"):
            raise PathSecurityError("Path must be absolute (start with /)")

        normalized = unicodedata.normalize("NFC", path)

        if ".." in normalized:
            raise PathSecurityError("Path traversal detected: .. not allowed")

        stripped = normalized.rstrip("/")
        if not stripped:
            return "/"

        return stripped

    @staticmethod
    def is_under_allowed_path(target_path: str, allowed_path: str) -> bool:
        """
        Exact component matching - prevents /var/mobile/Documents2 bypass.

        Args:
            target_path: The path to check.
            allowed_path: The allowed base path.

        Returns:
            True if target_path is under allowed_path (exact component match).
        """
        target_canonical = target_path.rstrip("/")
        allowed_canonical = allowed_path.rstrip("/")

        if target_canonical == allowed_canonical:
            return True

        if not target_canonical.startswith(allowed_canonical):
            return False

        next_char_index = len(allowed_canonical)
        if next_char_index >= len(target_canonical):
            return True

        return target_canonical[next_char_index] == "/"

    @staticmethod
    def _is_under_blocked_path(path: str) -> bool:
        """
        Check if path is under any blocked path.

        Args:
            path: The canonicalized path to check.

        Returns:
            True if path is under a blocked path.
        """
        for blocked in PathValidator.BLOCKED_PATHS:
            if blocked == "/":
                if path == "/":
                    return True
                continue

            if path == blocked:
                return True

            if path.startswith(blocked + "/"):
                return True

        return False

    @staticmethod
    def validate_path(path: str, resolved_path: str | None = None) -> tuple[bool, str]:
        """
        Full validation: canonicalize → resolve symlinks → traversal check
        → whitelist → blacklist.

        Args:
            path: The original path to validate.
            resolved_path: Optional pre-resolved symlink path (from guest side).

        Returns:
            Tuple of (is_valid, error_message).
        """
        try:
            canonical = PathValidator.canonicalize_path(path)
        except PathSecurityError as e:
            return False, str(e)

        check_path = resolved_path if resolved_path is not None else canonical

        if resolved_path is not None:
            try:
                check_path = PathValidator.canonicalize_path(resolved_path)
            except PathSecurityError as e:
                return False, f"Resolved path error: {e}"

        if PathValidator._is_under_blocked_path(check_path):
            return False, f"Path is in blocked area: {check_path}"

        is_allowed = False
        for allowed in PathValidator.ALLOWED_BASE_PATHS:
            if PathValidator.is_under_allowed_path(check_path, allowed):
                is_allowed = True
                break

        if not is_allowed:
            return False, f"Path is not in allowed areas: {check_path}"

        return True, ""
