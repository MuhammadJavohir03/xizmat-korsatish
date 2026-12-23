"""SQLite bazasining zaxira nusxasi (cron orqali, kuniga bir marta). README: "Zaxira nusxa".

Faylni oddiy nusxalash xavfli: yozish paytiga to'g'ri kelsa, nusxa buzilgan bo'ladi. sqlite3 backup API
ishlab turgan bazadan ham butun nusxa oladi. Serverda `sqlite3` dasturi bo'lishi shart emas.
--with-files: ochiq media va yopiq fayllar (sertifikat PDF'lari) ham arxivlanadi.
"""

import datetime as dt
import gzip
import shutil
import sqlite3
import tarfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

# Faqat shu buyruq yaratgan fayllar o'chiriladi (qo'lda olingan nusxalarga tegilmaydi).
PATTERNS = ("db-*.sqlite3.gz", "files-*.tar.gz")


class Command(BaseCommand):
    help = "SQLite bazasining zaxira nusxasini oladi va eski nusxalarni o'chiradi."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dest",
            default=str(settings.BASE_DIR / "backups"),
            help="Nusxalar papkasi (standart: loyiha ichidagi backups/).",
        )
        parser.add_argument("--keep", type=int, default=30, help="Necha kunlik nusxa saqlanadi.")
        parser.add_argument("--with-files", action="store_true", help="media/ va private/ ham.")

    def handle(self, *args, dest, keep, with_files, **options):
        if connection.vendor != "sqlite":
            raise CommandError("Bu buyruq faqat SQLite uchun. PostgreSQL: pg_dump (README).")
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")

        db_file = dest / f"db-{stamp}.sqlite3.gz"
        self._backup_sqlite(Path(settings.DATABASES["default"]["NAME"]), db_file)
        self.stdout.write(f"Baza: {db_file}")

        if with_files:
            files = dest / f"files-{stamp}.tar.gz"
            with tarfile.open(files, "w:gz") as tar:
                for folder in (settings.MEDIA_ROOT, settings.PRIVATE_MEDIA_ROOT):
                    folder = Path(folder)
                    if folder.exists():
                        tar.add(folder, arcname=folder.name)
            self.stdout.write(f"Fayllar: {files}")

        removed = self._purge(dest, keep)
        if removed:
            self.stdout.write(f"{removed} ta eski nusxa o'chirildi.")

    @staticmethod
    def _backup_sqlite(source: Path, target: Path) -> None:
        raw = target.with_suffix("")  # .sqlite3 (vaqtinchalik, siqilmagan)
        src = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
        dst = sqlite3.connect(raw)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        with raw.open("rb") as fin, gzip.open(target, "wb") as fout:
            shutil.copyfileobj(fin, fout)
        raw.unlink()

    @staticmethod
    def _purge(dest: Path, keep: int) -> int:
        border = dt.datetime.now().timestamp() - keep * 86400
        removed = 0
        for path in (p for pattern in PATTERNS for p in dest.glob(pattern)):
            if path.is_file() and path.stat().st_mtime < border:
                path.unlink()
                removed += 1
        return removed
