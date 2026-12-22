"""Gunicorn sozlamalari (prod). Qiymatlarni muhit o'zgaruvchilari bilan o'zgartirish mumkin."""

import multiprocessing
import os

bind = os.environ.get("GUNICORN_BIND", "0.0.0.0:8000")
# Standart: 2 × CPU + 1, lekin 8 tadan ko'p emas (kichik VPS xotirasi uchun)
workers = int(os.environ.get("GUNICORN_WORKERS", min(multiprocessing.cpu_count() * 2 + 1, 8)))
threads = int(os.environ.get("GUNICORN_THREADS", 2))
# Sertifikat PDF va Excel importi bir necha soniya olishi mumkin
timeout = int(os.environ.get("GUNICORN_TIMEOUT", 60))
graceful_timeout = 30
keepalive = 5
# Xotira sizib chiqmasligi uchun workerlar vaqti-vaqti bilan yangilanadi
max_requests = 1000
max_requests_jitter = 100
worker_tmp_dir = "/dev/shm"  # noqa: S108 — gunicorn heartbeat fayli, xotirada
# nginx bir xil Docker tarmog'ida: X-Forwarded-* sarlavhalariga ishoniladi
forwarded_allow_ips = os.environ.get("GUNICORN_FORWARDED_ALLOW_IPS", "*")
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info").lower()
