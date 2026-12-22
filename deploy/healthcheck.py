"""Docker HEALTHCHECK: /healthz/ 200 qaytarsa konteyner sog'.

Host sarlavhasi ALLOWED_HOSTS dagi birinchi domen bilan yuboriladi (aks holda Django 400 qaytaradi).
"""

import os
import sys
import urllib.request

host = os.environ.get("ALLOWED_HOSTS", "localhost").split(",")[0].strip().lstrip(".")
request = urllib.request.Request("http://127.0.0.1:8000/healthz/", headers={"Host": host})
try:
    with urllib.request.urlopen(request, timeout=4) as response:  # noqa: S310 — ichki manzil
        sys.exit(0 if response.status == 200 else 1)
except Exception:  # noqa: BLE001
    sys.exit(1)
