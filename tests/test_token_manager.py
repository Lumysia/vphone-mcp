"""
Tests for PreviewTokenManager security module.

Tests token generation, validation, expiry, single-use enforcement,
and thread safety per TDD-8.5.4.
"""

import hashlib
import hmac
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from vphone_mcp.security.token_manager import PreviewTokenManager


class TestTokenGeneration:
    """Test token generation functionality."""

    def test_generate_token_with_valid_operation_and_path(self) -> None:
        """Generate token with valid operation and path."""
        manager = PreviewTokenManager(secret="test_secret")
        token, expires_at = manager.generate_token(
            "delete", "/var/mobile/Documents/test.txt"
        )

        assert token is not None
        assert token.startswith("pv_")
        assert isinstance(expires_at, datetime)
        assert expires_at > datetime.now(timezone.utc)

    def test_token_format_is_correct(self) -> None:
        """Token format should be pv_<timestamp>_<random>_<hmac>."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        parts = token.split("_")
        assert len(parts) == 4
        assert parts[0] == "pv"
        assert parts[1].isdigit()
        assert len(parts[2]) == 32
        assert len(parts[3]) == 64

    def test_expiry_is_set_correctly(self) -> None:
        """Expiry should be 5 minutes from generation time."""
        manager = PreviewTokenManager(secret="test_secret")
        before = datetime.now(timezone.utc)
        token, expires_at = manager.generate_token(
            "delete", "/var/mobile/Documents/test.txt"
        )
        after = datetime.now(timezone.utc)

        expected_min = before + timedelta(
            seconds=PreviewTokenManager.TOKEN_EXPIRY_SECONDS - 1
        )
        expected_max = after + timedelta(
            seconds=PreviewTokenManager.TOKEN_EXPIRY_SECONDS + 1
        )

        assert expires_at >= expected_min
        assert expires_at <= expected_max

    def test_unique_tokens_generated_for_same_inputs(self) -> None:
        """Each token should be unique due to random component."""
        manager = PreviewTokenManager(secret="test_secret")
        token1, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")
        token2, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        assert token1 != token2


class TestTokenValidation:
    """Test token validation functionality."""

    def test_valid_token_passes(self) -> None:
        """Valid token should pass validation."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is True
        assert error is None

    def test_expired_token_fails(self) -> None:
        """Expired token should fail validation."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        old_timestamp = str(int(time.time()) - 400)
        parts = token.split("_")
        parts[1] = old_timestamp

        signature_data = (
            f"{old_timestamp}:{parts[2]}:delete:/var/mobile/Documents/test.txt"
        )
        expected_sig = hmac.new(
            b"test_secret", signature_data.encode(), hashlib.sha256
        ).hexdigest()
        parts[3] = expected_sig

        expired_token = "_".join(parts)

        is_valid, error = manager.validate_token(
            expired_token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is False
        assert "expired" in error.lower()

    def test_wrong_operation_fails(self) -> None:
        """Token bound to different operation should fail."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "rename", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is False
        assert "operation" in error.lower() or "signature" in error.lower()

    def test_wrong_path_fails(self) -> None:
        """Token bound to different path should fail."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/other.txt"
        )

        assert is_valid is False
        assert "path" in error.lower() or "signature" in error.lower()

    def test_tampered_hmac_fails(self) -> None:
        """Token with tampered HMAC should fail."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        parts = token.split("_")
        parts[3] = "0" * 64

        tampered_token = "_".join(parts)

        is_valid, error = manager.validate_token(
            tampered_token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is False
        assert "signature" in error.lower() or "invalid" in error.lower()

    def test_used_token_fails_single_use(self) -> None:
        """Token should fail after being used once."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid1, error1 = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )
        assert is_valid1 is True

        manager.invalidate_token(token)

        is_valid2, error2 = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid2 is False
        assert "used" in error2.lower() or "invalid" in error2.lower()

    def test_malformed_token_fails(self) -> None:
        """Malformed token should fail validation."""
        manager = PreviewTokenManager(secret="test_secret")

        is_valid, error = manager.validate_token(
            "invalid_token", "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is False
        assert "invalid" in error.lower() or "format" in error.lower()

    def test_wrong_prefix_fails(self) -> None:
        """Token without pv_ prefix should fail."""
        manager = PreviewTokenManager(secret="test_secret")

        is_valid, error = manager.validate_token(
            "xx_1234567890_abcdef_0123456789",
            "delete",
            "/var/mobile/Documents/test.txt",
        )

        assert is_valid is False


class TestTokenInvalidation:
    """Test token invalidation functionality."""

    def test_token_works_before_invalidation(self) -> None:
        """Token should work before invalidation."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is True
        assert error is None

    def test_token_fails_after_invalidation(self) -> None:
        """Token should fail after invalidation."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        manager.invalidate_token(token)

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is False

    def test_invalidate_nonexistent_token_no_error(self) -> None:
        """Invalidating nonexistent token should not raise error."""
        manager = PreviewTokenManager(secret="test_secret")

        manager.invalidate_token("pv_nonexistent_token")

    def test_double_invalidation_no_error(self) -> None:
        """Double invalidation should not raise error."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        manager.invalidate_token(token)
        manager.invalidate_token(token)


class TestEdgeCases:
    """Test edge cases and special scenarios."""

    def test_empty_operation(self) -> None:
        """Empty operation should still generate valid token."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is True

    def test_empty_path(self) -> None:
        """Empty path should still generate valid token."""
        manager = PreviewTokenManager(secret="test_secret")
        token, _ = manager.generate_token("delete", "")

        is_valid, error = manager.validate_token(token, "delete", "")

        assert is_valid is True

    def test_special_characters_in_path(self) -> None:
        """Special characters in path should work correctly."""
        manager = PreviewTokenManager(secret="test_secret")
        special_path = "/var/mobile/Documents/test file (1) [2].txt"

        token, _ = manager.generate_token("delete", special_path)

        is_valid, error = manager.validate_token(token, "delete", special_path)

        assert is_valid is True

    def test_unicode_in_path(self) -> None:
        """Unicode characters in path should work correctly."""
        manager = PreviewTokenManager(secret="test_secret")
        unicode_path = "/var/mobile/Documents/测试文件_файл_αρχείο.txt"

        token, _ = manager.generate_token("delete", unicode_path)

        is_valid, error = manager.validate_token(token, "delete", unicode_path)

        assert is_valid is True

    def test_very_long_path(self) -> None:
        """Very long path should work correctly."""
        manager = PreviewTokenManager(secret="test_secret")
        long_path = "/var/mobile/Documents/" + "a" * 1000 + ".txt"

        token, _ = manager.generate_token("delete", long_path)

        is_valid, error = manager.validate_token(token, "delete", long_path)

        assert is_valid is True


class TestThreadSafety:
    """Test thread safety of token operations."""

    def test_concurrent_token_generation(self) -> None:
        """Concurrent token generation should be thread-safe."""
        manager = PreviewTokenManager(secret="test_secret")
        tokens: list[str] = []
        errors: list[Exception] = []

        def generate_tokens() -> None:
            try:
                for _ in range(100):
                    token, _ = manager.generate_token(
                        "delete", "/var/mobile/Documents/test.txt"
                    )
                    tokens.append(token)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=generate_tokens) for _ in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(tokens) == 1000
        assert len(set(tokens)) == 1000

    def test_concurrent_validate_and_invalidate(self) -> None:
        """Concurrent validation and invalidation should be thread-safe."""
        manager = PreviewTokenManager(secret="test_secret")
        tokens = [
            manager.generate_token("delete", f"/var/mobile/Documents/{i}.txt")[0]
            for i in range(100)
        ]

        success_count = 0
        fail_count = 0
        lock = threading.Lock()
        errors: list[Exception] = []

        def validate_and_invalidate(token: str) -> None:
            nonlocal success_count, fail_count
            try:
                is_valid, _ = manager.validate_token(
                    token, "delete", f"/var/mobile/Documents/{tokens.index(token)}.txt"
                )
                with lock:
                    if is_valid:
                        success_count += 1
                        manager.invalidate_token(token)
                    else:
                        fail_count += 1
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=validate_and_invalidate, args=(t,)) for t in tokens
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert success_count >= 1


class TestSecretHandling:
    """Test secret handling and environment integration."""

    def test_custom_secret(self) -> None:
        """Custom secret should work correctly."""
        manager = PreviewTokenManager(secret="my_custom_secret")
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is True

    def test_different_secrets_generate_incompatible_tokens(self) -> None:
        """Tokens from different secrets should not validate."""
        manager1 = PreviewTokenManager(secret="secret1")
        manager2 = PreviewTokenManager(secret="secret2")

        token, _ = manager1.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager2.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is False

    def test_default_secret_from_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Default secret should come from VPHONE_API_TOKEN environment variable."""
        monkeypatch.setenv("VPHONE_API_TOKEN", "env_secret_value")

        manager = PreviewTokenManager()
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is True

    def test_fallback_secret_when_env_not_set(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Should use fallback secret when environment variable not set."""
        monkeypatch.delenv("VPHONE_API_TOKEN", raising=False)

        manager = PreviewTokenManager()
        token, _ = manager.generate_token("delete", "/var/mobile/Documents/test.txt")

        is_valid, error = manager.validate_token(
            token, "delete", "/var/mobile/Documents/test.txt"
        )

        assert is_valid is True
