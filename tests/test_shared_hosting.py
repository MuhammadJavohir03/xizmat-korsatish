"""Oddiy (shared) hosting: SQLite, bazadagi kesh, nginx'siz. README: "Oddiy hostingga o'rnatish"."""

import gzip
import os
import sqlite3
import subprocess
import sys
import time

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command

KEYS = {
    "SECRET_KEY": "x",
    "ALLOWED_HOSTS": "example.uz",
    "FIELD_ENCRYPTION_KEY": "8Rzv4m0xb0d1bM5TQnXg8gVQ1C1wq7xS2b9Hk7GZ1nU=",
    "PII_HMAC_KEY": "k",
    "IP_HASH_KEY": "k",
}


def _run_prod(code: str, tmp_path, **extra) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "PATH", "TEMP", "TMP"}}
    # Bo'sh qiymatlar ham beriladi: aks holda loyihadagi .env dan o'qiladi.
    env |= KEYS | {
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'db.sqlite3').as_posix()}",
        "CACHE_URL": "",
        "RATELIMIT_IP_META_KEY": "",
        "SERVE_MEDIA": "False",
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
    }
    env |= extra
    prelude = "import django; django.setup();"
    return subprocess.run(
        [sys.executable, "-c", prelude + code],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_empty_cache_url_uses_database_cache_and_checks_pass(tmp_path):
    code = (
        "from django.conf import settings as s;"
        "assert s.CACHES['default']['BACKEND'].endswith('db.DatabaseCache'), s.CACHES;"
        "assert s.RATELIMIT_IP_META_KEY == 'REMOTE_ADDR';"
        "from django.core.management import call_command;"
        "call_command('check')"  # django_ratelimit.E003 bo'lsa SystemCheckError
    )
    result = _run_prod(code, tmp_path)
    assert result.returncode == 0, result.stderr


def test_redis_cache_keeps_ratelimit_checks(tmp_path):
    code = (
        "from django.conf import settings as s;"
        "assert 'django_ratelimit.E003' not in s.SILENCED_SYSTEM_CHECKS;"
        "assert s.RATELIMIT_IP_META_KEY == 'HTTP_X_REAL_IP'"
    )
    result = _run_prod(
        code, tmp_path, CACHE_URL="redis://redis:6379/1", RATELIMIT_IP_META_KEY="HTTP_X_REAL_IP"
    )
    assert result.returncode == 0, result.stderr


def test_sqlite_runs_in_wal_mode(tmp_path):
    code = (
        "from django.db import connection;"
        "c = connection.cursor();"
        "assert c.execute('PRAGMA journal_mode').fetchone()[0] == 'wal';"
        "assert connection.transaction_mode == 'IMMEDIATE'"
    )
    result = _run_prod(code, tmp_path)
    assert result.returncode == 0, result.stderr


def test_serve_media_without_nginx(tmp_path):
    code = (
        "from django.urls import resolve;"
        "from django.views.static import serve;"
        "assert resolve('/media/site/logo.png').func is serve"
    )
    result = _run_prod(code, tmp_path, SERVE_MEDIA="True")
    assert result.returncode == 0, result.stderr


def test_media_not_served_by_default(tmp_path):
    code = (
        "from django.urls import resolve, Resolver404;\n"
        "try:\n"
        "    resolve('/media/site/logo.png')\n"
        "except Resolver404:\n"
        "    pass\n"
        "else:\n"
        "    raise AssertionError('media ochiq')\n"
    )
    result = _run_prod(code, tmp_path)
    assert result.returncode == 0, result.stderr


def _make_db(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE t (x TEXT)")
    con.execute("INSERT INTO t VALUES ('sertifikat')")
    con.commit()
    con.close()


def test_backup_db_creates_readable_copy_and_purges_old(tmp_path, monkeypatch):
    source = tmp_path / "live.sqlite3"
    _make_db(source)
    monkeypatch.setitem(settings.DATABASES["default"], "NAME", str(source))
    dest = tmp_path / "backups"
    dest.mkdir()
    old = dest / "db-20200101-000000.sqlite3.gz"
    old.write_bytes(b"old")
    manual = dest / "db-qolda-olingan.sqlite3"  # buyruq yaratmagan fayl: tegilmaydi
    manual.write_bytes(b"manual")
    month_ago = time.time() - 40 * 86400
    os.utime(old, (month_ago, month_ago))
    os.utime(manual, (month_ago, month_ago))

    call_command("backup_db", dest=str(dest), keep=30)

    copies = list(dest.glob("db-*.sqlite3.gz"))
    assert len(copies) == 1 and copies[0] != old
    restored = tmp_path / "restored.sqlite3"
    restored.write_bytes(gzip.decompress(copies[0].read_bytes()))
    con = sqlite3.connect(restored)
    assert con.execute("SELECT x FROM t").fetchone() == ("sertifikat",)
    con.close()
    assert manual.exists()


def test_backup_db_with_files(tmp_path, monkeypatch):
    source = tmp_path / "live.sqlite3"
    _make_db(source)
    monkeypatch.setitem(settings.DATABASES["default"], "NAME", str(source))
    (settings.PRIVATE_MEDIA_ROOT / "cert.pdf").write_bytes(b"%PDF")
    dest = tmp_path / "backups"

    call_command("backup_db", dest=str(dest), with_files=True)

    import tarfile

    (archive,) = dest.glob("files-*.tar.gz")
    with tarfile.open(archive) as tar:
        names = tar.getnames()
    assert f"{settings.PRIVATE_MEDIA_ROOT.name}/cert.pdf" in names


def test_backup_db_refuses_non_sqlite(monkeypatch):
    from django.db import connection

    monkeypatch.setattr(connection, "vendor", "postgresql")
    with pytest.raises(CommandError):
        call_command("backup_db")
