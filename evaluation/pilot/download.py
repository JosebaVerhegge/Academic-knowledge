"""Download only explicitly catalogued open-access PDFs into the private pilot folder.

Run from repository root: python evaluation/pilot/download.py
Requires internet access; no credentials, paid APIs or third-party models.
"""
import json
import re
import hashlib
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
DEST = HERE.parents[1] / "corpus" / "pilot"
MAX_BYTES = 64 * 1024 * 1024


def main():
    catalog = json.loads((HERE / "sports_sociology.json").read_text(encoding="utf-8"))
    DEST.mkdir(parents=True, exist_ok=True)
    counts = {"downloaded": 0, "existing": 0, "manual": 0, "failed": 0}
    for article in catalog["articles"]:
        ident = article["id"]
        if not re.fullmatch(r"[a-z0-9-]+", ident):
            raise ValueError("Invalid catalogue identifier")
        target = DEST / (ident + ".pdf")
        if target.exists():
            counts["existing"] += 1
            print(f"EXISTS {target.name} (verify article identity)")
            continue
        url = article.get("pdf_url")
        if not url:
            counts["manual"] += 1
            print(f"MANUAL {ident}: {article['source_url']}")
            continue
        tmp = target.with_suffix(".pdf.part")
        try:
            if urlsplit(url).scheme != "https":
                raise ValueError("Only HTTPS is supported")
            req = Request(url, headers={"User-Agent": "AcademicKnowledge-Pilot/0.4 (local research)", "Accept": "application/pdf"})
            with urlopen(req, timeout=30) as response:
                if urlsplit(response.geturl()).scheme != "https":
                    raise ValueError("Unexpected non-HTTPS final URL")
                data = response.read(MAX_BYTES + 1)
            if not data.startswith(b"%PDF-") or len(data) > MAX_BYTES or b"%%EOF" not in data[-2048:]:
                raise ValueError("Not a complete PDF or exceeds size limit")
            tmp.write_bytes(data)
            if target.exists():
                raise FileExistsError("Destination already exists")
            tmp.rename(target)
            counts["downloaded"] += 1
            print(f"OK {target.name} {len(data)} bytes SHA256={hashlib.sha256(data).hexdigest()}")
        except Exception as exc:
            counts["failed"] += 1
            print(f"FAILED {ident}: {exc}; open {article['source_url']}")
        finally:
            tmp.unlink(missing_ok=True)
        time.sleep(1)
    print(json.dumps(counts))
    print("Verify title, DOI, version and license before importing. Keep corpus/ outside GitHub.")
    return int(bool(counts["failed"] or counts["manual"]))


if __name__ == "__main__":
    raise SystemExit(main())
