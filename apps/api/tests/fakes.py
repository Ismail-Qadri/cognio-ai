import re
from zlib import crc32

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
