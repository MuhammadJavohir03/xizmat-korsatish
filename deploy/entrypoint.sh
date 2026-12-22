#!/bin/sh
# Prod konteyner: migratsiyalar, so'ng asosiy buyruq (gunicorn yoki manage.py ...).
# RUN_MIGRATIONS=0 bilan o'chiriladi (masalan, bir nechta web konteyner bo'lsa, faqat bittasida).
set -e
if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
    python manage.py migrate --noinput
fi
exec "$@"
