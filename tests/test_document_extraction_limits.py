from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from app.services.documents import _join_limited, extract_text


def test_join_limited_stops_consuming_parts_when_limit_is_exceeded():
    consumed = []

    def parts():
        consumed.append("first")
        yield "x" * 500_001
        consumed.append("second")
        yield "unreachable"

    with pytest.raises(ValueError, match="500,000 character"):
        _join_limited(parts())
    assert consumed == ["first"]


def test_text_extraction_respects_character_limit(tmp_path):
    source = tmp_path / "notes.txt"
    source.write_text("x" * 500_001)
    with pytest.raises(ValueError, match="500,000 character"):
        extract_text(str(source))


def test_docx_extraction_reads_paragraphs_and_rejects_invalid_archive(tmp_path):
    source = tmp_path / "notes.docx"
    document = Document()
    document.add_paragraph("Dailywork document")
    document.save(source)
    assert extract_text(str(source)) == "Dailywork document"

    invalid = tmp_path / "invalid.docx"
    invalid.write_text("not a zip archive")
    with pytest.raises(ValueError, match="Invalid DOCX"):
        extract_text(str(invalid))


def test_pdf_extraction_rejects_more_than_one_hundred_pages(tmp_path):
    source = tmp_path / "large.pdf"
    writer = PdfWriter()
    for _ in range(101):
        writer.add_blank_page(width=72, height=72)
    with source.open("wb") as stream:
        writer.write(stream)
    with pytest.raises(ValueError, match="100 page"):
        extract_text(str(source))


def test_unsupported_document_extension_is_rejected(tmp_path):
    source = tmp_path / "payload.bin"
    source.write_bytes(b"data")
    with pytest.raises(ValueError, match="Supported"):
        extract_text(str(source))
