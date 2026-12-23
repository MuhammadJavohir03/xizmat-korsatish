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
