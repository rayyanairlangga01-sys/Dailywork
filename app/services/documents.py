from pathlib import Path
from zipfile import BadZipFile, ZipFile

from docx import Document
from pypdf import PdfReader

MAX_DOCUMENT_PAGES = 100
MAX_DOCX_UNCOMPRESSED_BYTES = 32 * 1024 * 1024
MAX_DOCX_ENTRIES = 10_000
MAX_EXTRACTED_CHARACTERS = 500_000


def _limit_text(value: str) -> str:
    if len(value) > MAX_EXTRACTED_CHARACTERS:
        raise ValueError("Extracted document text exceeds the 500,000 character limit")
    return value


def extract_text(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(path)
        if len(reader.pages) > MAX_DOCUMENT_PAGES:
            raise ValueError("PDF exceeds the 100 page limit")
        return _limit_text("\\n".join(page.extract_text() or "" for page in reader.pages))
    if ext == ".docx":
        try:
            with ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries) > MAX_DOCX_ENTRIES:
                    raise ValueError("DOCX contains too many archive entries")
                if sum(item.file_size for item in entries) > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise ValueError("DOCX uncompressed content exceeds the 32 MB limit")
        except BadZipFile as exc:
            raise ValueError("Invalid DOCX archive") from exc
        doc = Document(path)
        return _limit_text("\\n".join(p.text for p in doc.paragraphs))
    if ext in (".txt", ".md"):
        return _limit_text(Path(path).read_text(errors="replace"))
    raise ValueError("Supported: PDF, DOCX, TXT, MD")


def tidy_docx(source: str, target: str):
    doc = Document(source)
    for p in doc.paragraphs:
        p.text = " ".join(p.text.split())
    doc.save(target)
    return target
