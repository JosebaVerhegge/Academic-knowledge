"""Optional loopback-only GROBID adapter. Never sends a PDF to external hosts."""

import hashlib
import http.client
import uuid

from .bibliography import MAX_TEI_BYTES
from .ingest import MAX_BYTES


def extract_local(library, document_id, port=8070, timeout=180):
    if not 1 <= port <= 65535 or not 1 <= timeout <= 600:
        raise ValueError("Invalid GROBID port or timeout")
    if library.get(document_id) is None:
        raise ValueError("Unknown document ID")
    with library.pdf_path(document_id).open("rb") as handle:
        pdf = handle.read(MAX_BYTES + 1)
    if len(pdf) > MAX_BYTES or hashlib.sha256(pdf).hexdigest() != document_id:
        raise ValueError("Stored PDF exceeds limit or fails its original hash")
    boundary = uuid.uuid4().hex
    parts = []
    for key, value in [("consolidateHeader", "0"), ("consolidateCitations", "0"),
                       ("consolidateFunders", "0"), ("includeRawCitations", "1"),
                       ("teiCoordinates", "ref"), ("teiCoordinates", "biblStruct")]:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="input"; filename="article.pdf"\r\nContent-Type: application/pdf\r\n\r\n'.encode(), pdf, f'\r\n--{boundary}--\r\n'.encode()])
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        connection.request("POST", "/api/processFulltextDocument", body=b"".join(parts), headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/xml"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local GROBID returned HTTP {response.status}")
        data = response.read(MAX_TEI_BYTES + 1)
        if not data or len(data) > MAX_TEI_BYTES:
            raise ValueError("Empty or oversized GROBID response")
        return data
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError(f"Local GROBID unavailable: {exc}") from exc
    finally:
        connection.close()
