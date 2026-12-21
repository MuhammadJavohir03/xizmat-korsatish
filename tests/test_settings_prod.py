"""Prod sozlamalari: kalitlar bo'lmasa ishga tushmasligi kerak."""

import subprocess
import sys

from django.conf import settings


def _import_prod(env: dict) -> subprocess.CompletedProcess:
    code = "import config.settings.prod"
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _base_env():
    import os

    env = {k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "PATH", "TEMP", "TMP"}}
    # .env faylini o'qimasligi uchun alohida qiymatlar beramiz (bo'sh satrlar ham "bor" hisoblanadi).
    return env


def test_prod_refuses_to_start_without_keys(tmp_path):
    env = _base_env() | {
        "SECRET_KEY": "x",
        "DATABASE_URL": "sqlite:///x.db",
        "ALLOWED_HOSTS": "example.uz",
        "CACHE_URL": "locmemcache://",
        "FIELD_ENCRYPTION_KEY": "",
        "PII_HMAC_KEY": "",
        "IP_HASH_KEY": "",
    }
    result = _import_prod(env)
    assert result.returncode != 0
    assert "FIELD_ENCRYPTION_KEY" in result.stderr


def test_prod_security_flags():
    env = _base_env() | {
        "SECRET_KEY": "x",
        "DATABASE_URL": "sqlite:///x.db",
        "ALLOWED_HOSTS": "example.uz",
        "CACHE_URL": "locmemcache://",
        "FIELD_ENCRYPTION_KEY": "k",
        "PII_HMAC_KEY": "k",
        "IP_HASH_KEY": "k",
    }
    code = (
        "import config.settings.prod as s;"
        "assert s.SECURE_SSL_REDIRECT and s.SESSION_COOKIE_SECURE and s.CSRF_COOKIE_SECURE;"
        "assert s.SECURE_HSTS_SECONDS >= 31536000;"
        "assert s.DEBUG is False"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
