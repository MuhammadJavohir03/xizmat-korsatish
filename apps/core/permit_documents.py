"""Ruxsatnoma va tasdiqnomalarning asl PDF'lari (apps/core/permit_files/) va reyestr havolalari.

Serverdagi bazaga 0006_permit_documents migratsiyasi qo'shadi; seed_demo ham shu yerdan oladi.
Yangi hujjat admin'dan yuklanadi ("Ruxsat hujjatlari"), bu ro'yxatga qo'shish shart emas.
"""

from pathlib import Path

from django.core.files import File

FILES = Path(__file__).resolve().parent / "permit_files"
REGISTRY = "https://license.gov.uz/registry/"

OFFICIAL_URLS = {
    "№1853532": REGISTRY + "931249ab-fce5-47dc-a0e6-9c98cb099384",
    "№1924330": REGISTRY + "040d35e7-9416-4e78-8971-981860ae84e8",
    "№1924327": REGISTRY + "55ba4ba1-bb4b-4b2e-b706-cb5fa4559e31",
    "№956664": REGISTRY + "cdb1758e-edcf-4dfe-a9e9-19ad36521dcc",
    "№2092438": REGISTRY + "3e3c7413-8c71-4047-a60b-ca727bbb32e0",
}


def attach_permit_file(permit) -> None:
    """PDF, birinchi sahifa rasmi va reyestr havolasini qo'yadi (admin'da kiritilganiga tegmaydi)."""
    stem = permit.number.replace("№", "").strip()
    pdf, preview = FILES / f"{stem}.pdf", FILES / f"{stem}.webp"
    changed = []
    if not permit.official_url and permit.number in OFFICIAL_URLS:
        permit.official_url = OFFICIAL_URLS[permit.number]
        changed.append("official_url")
    if not permit.file and pdf.is_file():
        with pdf.open("rb") as fh:
            permit.file.save(pdf.name, File(fh), save=False)
        with preview.open("rb") as fh:
            permit.preview.save(preview.name, File(fh), save=False)
        changed += ["file", "preview"]
    if changed:
        permit.save(update_fields=changed)
