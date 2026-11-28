from pathlib import Path
from docx import Document
from pypdf import PdfReader

def extract_text(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    if ext == ".docx":
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    if ext in (".txt", ".md"):
        return Path(path).read_text(errors="replace")
    raise ValueError("Supported: PDF, DOCX, TXT, MD")

def tidy_docx(source: str, target: str):
    doc = Document(source)
    for p in doc.paragraphs:
        p.text = " ".join(p.text.split())
    doc.save(target)
    return target
