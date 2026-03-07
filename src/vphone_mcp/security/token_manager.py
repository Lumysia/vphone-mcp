"""
Preview token manager for two-step deletion security.

Manages HMAC-SHA256 signed tokens bound to specific operations and paths.
Implements single-use enforcement and expiry per TDD-8.5.4.
"""

import hashlib
import hmac
import os
import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional


class PreviewTokenManager:
    """Manages preview tokens for destructive operations."""

    __slots__ = ("_secret", "_used_tokens", "_lock")

    TOKEN_PREFIX: str = "pv_"
    TOKEN_EXPIRY_SECONDS: int = 300

    def __init__(self, secret: Optional[str] = None) -> None:
        """Initialize with optional secret (defaults to VPHONE_API_TOKEN env var)."""
        if secret is not None:
            self._secret = secret
        else:
            env_secret = os.environ.get("VPHONE_API_TOKEN")
            if env_secret is not None:
                self._secret = env_secret
            else:
                self._secret = "dev_fallback_secret_not_for_production"

        self._used_tokens: set[str] = set()
        self._lock = threading.Lock()

    def generate_token(self, operation: str, path: str) -> tuple[str, datetime]:
        """Generate HMAC-SHA256 token bound to operation + path.

        Args:
            operation: The operation type (e.g., 'delete', 'rename').
            path: The file path for the operation.

        Returns:
            tuple of (token, expires_at)
        """
        timestamp = int(datetime.now(timezone.utc).timestamp())
        random_hex = secrets.token_hex(16)

        signature = self._create_signature(timestamp, random_hex, operation, path)

        token = f"{self.TOKEN_PREFIX}{timestamp}_{random_hex}_{signature}"
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=self.TOKEN_EXPIRY_SECONDS
        )

        return token, expires_at

    def validate_token(
        self, token: str, operation: str, path: str
    ) -> tuple[bool, Optional[str]]:
        """Validate token: check signature, expiry, and path binding.

        Args:
            token: The token to validate.
            operation: The expected operation.
            path: The expected path.

        Returns:
            tuple of (is_valid, error_message)
        """
        if not token.startswith(self.TOKEN_PREFIX):
            return False, "Invalid token format: missing prefix"

        parts = token[len(self.TOKEN_PREFIX) :].split("_")
        if len(parts) != 3:
            return False, "Invalid token format: incorrect structure"

        try:
            timestamp_str, random_hex, provided_signature = parts
            timestamp = int(timestamp_str)
        except ValueError:
            return False, "Invalid token format: invalid timestamp"

        if len(random_hex) != 32:
            return False, "Invalid token format: invalid random component"

        if len(provided_signature) != 64:
            return False, "Invalid token format: invalid signature"

        expected_signature = self._create_signature(
            timestamp, random_hex, operation, path
        )
        if not hmac.compare_digest(provided_signature, expected_signature):
            return False, "Invalid token signature"

        now = datetime.now(timezone.utc)
        token_time = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        if (now - token_time).total_seconds() > self.TOKEN_EXPIRY_SECONDS:
            return False, "Token has expired"

        with self._lock:
            if token in self._used_tokens:
                return False, "Token has already been used"

        return True, None

    def invalidate_token(self, token: str) -> None:
        """Mark token as used (single-use enforcement).

        Args:
            token: The token to invalidate.
        """
        with self._lock:
            self._used_tokens.add(token)

    def _create_signature(
        self, timestamp: int, random_hex: str, operation: str, path: str
    ) -> str:
        """Create HMAC-SHA256 signature for verification.

        Args:
            timestamp: Unix timestamp.
            random_hex: Random component (32 hex chars).
            operation: The operation type.
            path: The file path.

        Returns:
            Hex-encoded HMAC-SHA256 signature.
        """
        message = f"{timestamp}:{random_hex}:{operation}:{path}"
        signature = hmac.new(
            self._secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return signature
