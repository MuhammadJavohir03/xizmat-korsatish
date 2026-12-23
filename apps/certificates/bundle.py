"""Bir nechta sertifikat PDF'ini bitta faylga birlashtirish (chop etish va yuborish uchun qulay)."""

import io

from django.http import HttpResponse


def merged_pdf(certificates) -> bytes:
    """Sertifikatlarni berilgan tartibda bitta PDF'ga qo'shadi.

    Har bir PDF'da bir xil fon va gerb rasmi bor: takrorlanganlari bitta obyektga qisqartiriladi,
    shuning uchun fayl hajmi sertifikatlar soniga qarab keskin oshmaydi.
    """
    from pypdf import PdfWriter

    writer = PdfWriter()
    for cert in certificates:
        with cert.pdf_file.open("rb") as fh:
            writer.append(io.BytesIO(fh.read()))
    writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def merged_pdf_response(certificates, filename: str) -> HttpResponse:
    response = HttpResponse(merged_pdf(certificates), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def preview_image(certificate) -> bytes | None:
    """Sertifikat PDF'ining birinchi sahifasi WebP rasm sifatida (tekshirish sahifasi uchun).

    Bir marta yaratiladi va PDF yonida (yopiq papkada) saqlanadi: certificates/2026/001.webp.
    pypdfium2 o'rnatilmagan yoki PDF buzuq bo'lsa None.
    """
    if not certificate.pdf_file:
        return None
    storage = certificate.pdf_file.storage
    name = certificate.pdf_file.name.rsplit(".", 1)[0] + ".webp"
    if storage.exists(name):
        with storage.open(name, "rb") as fh:
            return fh.read()
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return None
    with certificate.pdf_file.open("rb") as fh:
        data = fh.read()
    try:
        page = pdfium.PdfDocument(data)[0]
    except pdfium.PdfiumError:
        return None
    image = page.render(scale=2).to_pil().convert("RGB")
    image.thumbnail((1240, 1754))
    buf = io.BytesIO()
    image.save(buf, "WEBP", quality=85)
    from django.core.files.base import ContentFile

    storage.save(name, ContentFile(buf.getvalue()))
    return buf.getvalue()
