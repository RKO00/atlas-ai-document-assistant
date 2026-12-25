"""Text extraction and bounded, overlapping chunks with source locations."""
import io
import re
import zipfile
from pathlib import Path
from pypdf import PdfReader
from docx import Document

MAX_UPLOAD = 10 * 1024 * 1024
MAX_CHUNKS = 240

def extract(name: str, blob: bytes):
    suffix = Path(name).suffix.lower()
    if not blob or len(blob) > MAX_UPLOAD:
        raise ValueError("File must be nonempty and at most 10 MB.")
    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(blob))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")
        if len(reader.pages) > 150:
            raise ValueError("Limit: 150 PDF pages.")
        return [(f"Page {i}", p.extract_text() or "") for i, p in enumerate(reader.pages, 1)]
    if suffix == ".docx":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            if sum(i.file_size for i in z.infolist()) > 50 * 1024 * 1024:
                raise ValueError("Expanded DOCX exceeds size limit.")
        doc = Document(io.BytesIO(blob))
        text = "\n".join(p.text for p in doc.paragraphs)
        for table in doc.tables:
            text += "\n" + "\n".join(" | ".join(c.text for c in row.cells) for row in table.rows)
        return [("Document", text)]
    if suffix == ".txt":
        return [("Document", blob.decode("utf-8-sig"))]
    raise ValueError("Supported formats: PDF, DOCX, TXT.")

def chunk_sections(sections, size=1000, overlap=160):
    chunks = []
    for location, raw in sections:
        text = re.sub(r"\s+", " ", raw).strip()
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                split = text.rfind(" ", start + size // 2, end)
                if split > start:
                    end = split
            content = text[start:end].strip()
            if content:
                chunks.append({"location": location, "text": content})
            if len(chunks) > MAX_CHUNKS:
                raise ValueError("Document exceeds 240 text chunks. Split it into smaller files.")
            if end == len(text):
                break
            start = max(start + 1, end - overlap)
    if not chunks:
        raise ValueError("No readable text. Scanned PDFs require OCR first.")
    return chunks
