"""g bosqichi: deploy fayllari bir-biriga mos (Docker bu kompyuterda yo'q, shuning uchun matn darajasida)."""

import runpy

from django.conf import settings

ROOT = settings.BASE_DIR


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_gunicorn_config_loads(monkeypatch):
    monkeypatch.setenv("GUNICORN_WORKERS", "3")
    conf = runpy.run_path(str(ROOT / "deploy" / "gunicorn.conf.py"))
    assert conf["workers"] == 3
    assert conf["bind"] == "0.0.0.0:8000"
    assert conf["timeout"] >= 60


def test_dockerfile_prod_target_runs_as_non_root():
    dockerfile = _read("Dockerfile")
    prod = dockerfile.split("AS prod", 1)[1]
    assert "USER app" in prod
    assert "requirements/prod.txt" in prod
    assert "collectstatic" in prod
    assert "libpango" in dockerfile  # WeasyPrint


def test_prod_compose_matches_nginx_and_settings():
    compose = _read("docker-compose.prod.yml")
    nginx = _read("deploy/nginx.conf.example")
    assert "RATELIMIT_IP_META_KEY: HTTP_X_REAL_IP" in compose
    assert "X-Real-IP $remote_addr" in nginx
    assert "X-Forwarded-Proto $scheme" in nginx  # prod: SECURE_PROXY_SSL_HEADER
    assert "server web:8000" in nginx
    # Shaxsiy fayllar nginx orqali ochiq berilmaydi
    nginx_service = compose.split("\n  nginx:", 1)[1].split("\nvolumes:", 1)[0]
    assert "private" not in nginx_service


def test_dockerignore_excludes_secrets():
    ignored = _read(".dockerignore").split()
    for name in (".env", "private", "media", "db.sqlite3"):
        assert name in ignored
