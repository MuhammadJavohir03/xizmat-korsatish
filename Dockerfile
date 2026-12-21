# syntax=docker/dockerfile:1
# Dev: docker compose up (target: dev). Prod target g) bosqichida to'ldiriladi (gunicorn, collectstatic, non-root).
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# gettext: tarjimalarni kompilyatsiya qilish uchun.
# S bosqichida WeasyPrint uchun Pango va shriftlar qo'shiladi.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gettext \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

FROM base AS dev
COPY requirements/ requirements/
RUN pip install -r requirements/dev.txt
COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
