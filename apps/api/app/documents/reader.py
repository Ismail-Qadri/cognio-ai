"""Turns an uploaded file into small pieces of text that remember their page."""

import re
from io import BytesIO
from itertools import pairwise
from pathlib import PurePath
from zipfile import BadZipFile, ZipFile

from docx import Document as open_docx
from docx.opc.exceptions import OpcError
from docx.table import Table
from lxml.etree import LxmlError
from pydantic import BaseModel
from pypdf import PdfReader
from pypdf.errors import PyPdfError

CHUNK_LENGTH = 1500  # About 250 words: enough for one idea, small enough to be specific.
SHORTEST_OVERLAP = 20
CHUNK_OVERLAP = 200  # Repeats a little text, so a sentence cut in two is whole in one piece.
MAX_CHUNKS = 50  # The free embedding limit is 100 pieces a minute, shared by everyone.
MAX_PAGES = 200
MAX_UNZIPPED_BYTES = 50_000_000  # A Word file is a ZIP, and a tiny ZIP can hold a huge file.


class UnreadableDocument(Exception):
    """The file can't be used. The message is safe to show to users."""


class Chunk(BaseModel):
    text: str
    page: int | None


def read_document(name: str, content: bytes) -> list[Chunk]:
    """This can take a while for a large PDF, so don't call it directly from async code."""
    extension = PurePath(name).suffix.lower()
    if extension == ".pdf":
        pages = _read_pdf(content)
    elif extension == ".docx":
        pages = [(None, _read_word(content))]
    elif extension in (".txt", ".md"):
        pages = [(None, _read_text(content))]
    else:
        raise UnreadableDocument("Use a PDF, Word (.docx), TXT or MD file.")

    chunks = [Chunk(text=text, page=page) for page, full in pages for text in split_text(full)]
    if not chunks:
        raise UnreadableDocument(
            "No text was found. Scanned pages are images, which Cognio AI can't read yet."
        )
    if len(chunks) > MAX_CHUNKS:
        raise UnreadableDocument(
            "This document is too long. The limit is about 25 full pages of text."
        )
    return chunks


def _read_pdf(content: bytes) -> list[tuple[int | None, str]]:
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise UnreadableDocument("This PDF has a password. Remove it, then try again.")
        if len(reader.pages) > MAX_PAGES:
            raise UnreadableDocument(f"This PDF has more than {MAX_PAGES} pages.")
        return [(number, page.extract_text()) for number, page in enumerate(reader.pages, start=1)]
    except UnreadableDocument:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise UnreadableDocument("This PDF is damaged and can't be read.") from error


def _read_word(content: bytes) -> str:
    """Word files don't store page numbers, so their sources show only the document name."""
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(file.file_size for file in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise UnreadableDocument("This Word file is too large.")
        parts = []
        for block in open_docx(BytesIO(content)).iter_inner_content():
            if isinstance(block, Table):
                parts.append("\n".join(_read_row(row) for row in block.rows))
            else:
                parts.append(block.text)
        return "\n".join(parts)
    except (BadZipFile, OpcError, LxmlError, KeyError, ValueError) as error:
        raise UnreadableDocument("This Word file is damaged or has a password.") from error


def _read_row(row) -> str:
    # A merged cell appears once for each column it covers, so keep only the first.
    cells = {id(cell._tc): cell.text.strip() for cell in row.cells}
    return " | ".join(cells.values())


def _read_text(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise UnreadableDocument("Save this file as UTF-8 text, then try again.") from error


def split_text(text: str) -> list[str]:
    text = text.replace("\x00", "")  # PostgreSQL can't store this character.
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\s*\n\s*\n\s*", "\n\n", text).strip()

    pieces = []
    start = 0
    while start < len(text):
        end = _find_end(text, start)
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end == len(text):
            break
        start = _find_start(text, end)
    return pieces


def _find_end(text: str, start: int) -> int:
    """End at a paragraph if possible, then a sentence, then a word."""
    limit = start + CHUNK_LENGTH
    if limit >= len(text):
        return len(text)
    earliest = start + CHUNK_LENGTH * 2 // 3
    for boundary in ("\n\n", ". ", "\n", " "):
        position = text.rfind(boundary, earliest, limit)
        if position != -1:
            return position + len(boundary)
    return limit


def _find_start(text: str, previous_end: int) -> int:
    """Step back for the overlap, then forward to the start of a word."""
    position = previous_end - CHUNK_OVERLAP
    space = text.find(" ", position, previous_end)
    return space + 1 if space != -1 else position


def join_pieces(pieces: list[str]) -> list[str]:
    """Remove the repeated text between neighbours, so nothing is read or counted twice."""
    joined = pieces[:1]
    for previous, piece in pairwise(pieces):
        longest = min(len(previous), len(piece), CHUNK_OVERLAP + 1)
        # A very short match is a coincidence, such as two pages that end and start with "a".
        lengths = range(longest, SHORTEST_OVERLAP - 1, -1)
        repeated = next((n for n in lengths if previous.endswith(piece[:n])), 0)
        joined.append(piece[repeated:].strip())
    return joined
