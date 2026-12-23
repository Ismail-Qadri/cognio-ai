import re
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

from docx import Document

from app.ai.embeddings import EMBEDDING_DIMENSIONS


class FakeEmbedder:
    """Texts that share words get similar vectors. Real models compare meaning instead."""

    async def embed_document(self, name: str, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    async def embed_question(self, question: str) -> list[float]:
        return self._vector(question)

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            vector[crc32(word.encode()) % EMBEDDING_DIMENSIONS] += 1
        return vector


def make_pdf(*pages: str) -> bytes:
    """Build a small real PDF with one line of text per page."""
    count = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {count} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET"
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")

    pdf = "%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    size = len(objects) + 1
    pdf += f"xref\n0 {size}\n0000000000 65535 f \n{table}"
    pdf += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{pdf.index('xref')}\n%%EOF"
    return pdf.encode("latin-1")


def make_word(*blocks: str | list[list[str]]) -> bytes:
    """Build a real Word file. Text becomes a paragraph, and a list of rows becomes a table."""
    document = Document()
    for block in blocks:
        if isinstance(block, str):
            document.add_paragraph(block)
            continue
        table = document.add_table(rows=len(block), cols=len(block[0]))
        for row, values in zip(table.rows, block, strict=True):
            for cell, value in zip(row.cells, values, strict=True):
                cell.text = value
    file = BytesIO()
    document.save(file)
    return file.getvalue()


def make_zip(name: str, size: int) -> bytes:
    file = BytesIO()
    with ZipFile(file, "w", ZIP_DEFLATED) as archive:
        archive.writestr(name, b"0" * size)
    return file.getvalue()


def _place(number: int, name: str, category: str, lat: float, lon: float) -> dict:
    return {
        "id": f"node/{number}",
        "name": name,
        "other_names": "",
        "category": category,
        "address": "",
        "lat": lat,
        "lon": lon,
    }


# A tiny city. One hundredth of a degree north is about 1.1 km.
TESTVILLE = {
    "city": "Testville",
    "downloaded": "2026-12-23",
    "places": [
        _place(1, "Old Town", "area", 26.85, 80.95),
        _place(2, "Old Town", "metro_station", 26.851, 80.95),
        _place(3, "Near Hospital", "hospital", 26.86, 80.95),
        _place(4, "Far Hospital", "hospital", 26.88, 80.95),
        _place(5, "Corner Hospital", "hospital", 26.876, 80.979),
        _place(6, "Green Park", "park", 26.85, 80.951),
    ],
}
