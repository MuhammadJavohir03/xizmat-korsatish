# syntax=docker/dockerfile:1
# Dev:  docker compose up --build                       (target: dev, kod volume bilan ulanadi)
# Prod: docker compose -f docker-compose.prod.yml up -d (target: prod, gunicorn, non-root)

# --- 1. Frontend: Tailwind CSS va vendor fayllar (node faqat yig'ishda kerak) ----------------
FROM node:22-alpine AS assets
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ frontend/
COPY static/ static/
COPY templates/ templates/
COPY apps/ apps/
COPY scripts/copy-vendor.mjs scripts/
RUN npm run build

# --- 2. Umumiy asos: Python va WeasyPrint kutubxonalari -------------------------------------
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# gettext: tarjimalar. Pango/HarfBuzz: WeasyPrint (sertifikat PDF). Shriftlar PDF ichiga static/fonts/pdf dan
# joylanadi; fonts-dejavu-core faqat zaxira.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gettext \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# --- 3. Dev ---------------------------------------------------------------------------------
FROM base AS dev
COPY requirements/ requirements/
RUN pip install -r requirements/dev.txt
COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# --- 4. Prod --------------------------------------------------------------------------------
FROM base AS prod
COPY requirements/ requirements/
RUN pip install -r requirements/prod.txt
COPY . .
COPY --from=assets /app/static/css/main.css static/css/main.css
COPY --from=assets /app/static/js/vendor/ static/js/vendor/
COPY --from=assets /app/templates/icons/ templates/icons/

# collectstatic va compilemessages yig'ish paytida: haqiqiy kalitlar kerak emas, vaqtinchalik qiymatlar beriladi.
RUN SECRET_KEY=build FIELD_ENCRYPTION_KEY=build PII_HMAC_KEY=build IP_HASH_KEY=build \
    DATABASE_URL=sqlite:////tmp/build.db CACHE_URL=locmemcache:// ALLOWED_HOSTS=build \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    sh -c "python manage.py collectstatic --noinput -v0 && python manage.py compilemessages -v0"

RUN useradd --system --uid 1000 --home /app app \
    && mkdir -p /app/media /app/private \
    && chown -R app:app /app/media /app/private
USER app

ENV DJANGO_SETTINGS_MODULE=config.settings.prod
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python deploy/healthcheck.py
ENTRYPOINT ["sh", "deploy/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "-c", "deploy/gunicorn.conf.py"]
