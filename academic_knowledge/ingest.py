"""PDF ingestion with immutable originals and page-level provenance."""

import hashlib
import io
import os
import tempfile
from pathlib import Path

from pypdf import PdfReader, __version__ as pypdf_version

from .store import Library

MAX_BYTES = 64 * 1024 * 1024


def _write_original(target: Path, data: bytes, digest: str):
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError("Stored original is corrupt")
        return
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def read_pdf_bytes(source: Path):
    if source.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")
    with source.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Empty PDF or exceeds the 64 MiB prototype limit")
    return data


def import_pdf(library: Library, source: Path, *, source_name: str | None = None):
    source = Path(source)
    name = source.name if source_name is None else source_name
    if not name or Path(name).name != name or '/' in name or '\\' in name or any(ord(c) < 32 for c in name) or not name.lower().endswith('.pdf'):
        raise ValueError('Invalid original PDF filename')
    data = read_pdf_bytes(source)
    digest = hashlib.sha256(data).hexdigest()
    target = library.pdf_path(digest)
    existing = library.get(digest)
    if existing is not None:
        _write_original(target, data, digest)
        return {"status": "duplicate", **existing}
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported in this prototype")
    pages = [(page.extract_text() or "").replace("\x00", "") for page in reader.pages]
    if not pages:
        raise ValueError("PDF has no pages")
    metadata = reader.metadata
    record = {
        "id": digest,
        "source_name": name,
        "title": str((metadata.title if metadata else None) or Path(name).stem).strip() or Path(name).stem,
        "author_text": str((metadata.author if metadata else None) or "").strip(),
        "page_count": len(pages),
        "text_pages": sum(bool(page.strip()) for page in pages),
        "extractor": f"pypdf/{pypdf_version}",
    }
    _write_original(target, data, digest)
    inserted = library.save(record, pages)
    status = ("imported" if record["text_pages"] == len(pages) else
              "no_text" if not record["text_pages"] else "partial_text")
    return {"status": status if inserted else "duplicate", **library.get(digest)}


def discover(paths):
    for value in paths:
        path = Path(value)
        if path.is_dir():
            yield from sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")
        else:
            yield path
