"""Resumable local bibliography extraction: each successful document is committed independently."""

from .bibliography import Bibliography
from .grobid import extract_local


def enrich_pending(library, port=8070, timeout=180, limit=None):
    if limit is not None and not 1 <= limit <= 100000:
        raise ValueError("Limit must be between 1 and 100000 documents")
    if not 1 <= port <= 65535 or not 1 <= timeout <= 600:
        raise ValueError("Invalid GROBID port or timeout")
    bibliography = Bibliography(library)
    with library.connect() as db:
        ids = [r[0] for r in db.execute("""SELECT d.id FROM documents d LEFT JOIN bibliography_current c
            ON d.id=c.document_id WHERE c.run_id IS NULL ORDER BY d.id LIMIT ?""", (-1 if limit is None else limit,))]
    for document_id in ids:
        try:
            result = bibliography.ingest(document_id, extract_local(library, document_id, port, timeout), "local_grobid")
            yield {"status": "enriched", **result}
        except Exception as exc:
            yield {"document_id": document_id, "status": "error", "error": str(exc)}


def bibliography_status(library):
    with library.connect() as db:
        total, enriched = db.execute("""SELECT count(*), count(c.run_id) FROM documents d
            LEFT JOIN bibliography_current c ON d.id=c.document_id""").fetchone()
    return {"documents": total, "enriched": enriched, "pending": total-enriched}
