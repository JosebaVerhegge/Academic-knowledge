"""Versioned TEI bibliography extraction and conservative corpus linking."""

import hashlib
import json
import re
import unicodedata
from collections import defaultdict

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
MAX_TEI_BYTES = 32 * 1024 * 1024
PARSER_VERSION = "tei/2"

SCHEMA = """
CREATE TABLE IF NOT EXISTS bibliography_runs (
    id INTEGER PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id),
    source TEXT NOT NULL CHECK (source IN ('local_grobid', 'supplied_tei')),
    tei_sha TEXT NOT NULL,
    parser_version TEXT NOT NULL,
    tei_xml BLOB NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(document_id, source, tei_sha, parser_version)
);
CREATE TABLE IF NOT EXISTS bibliography_current (
    document_id TEXT PRIMARY KEY REFERENCES documents(id),
    run_id INTEGER NOT NULL UNIQUE REFERENCES bibliography_runs(id)
);
CREATE TABLE IF NOT EXISTS bibliography_refs (
    run_id INTEGER NOT NULL REFERENCES bibliography_runs(id),
    ref_id TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (run_id, ref_id),
    UNIQUE (run_id, ordinal)
);
CREATE TABLE IF NOT EXISTS citation_mentions (
    run_id INTEGER NOT NULL REFERENCES bibliography_runs(id),
    ordinal INTEGER NOT NULL,
    mention_json TEXT NOT NULL,
    PRIMARY KEY (run_id, ordinal)
);
"""


def _text(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def _find(node, path):
    return node.find(path, NS) if node is not None else None


def _all(node, path):
    return node.findall(path, NS) if node is not None else []


def normalize_doi(value):
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip(), flags=re.I)
    return value.casefold() if re.fullmatch(r"10\.\d{4,9}/[^\s<>\"\x00-\x1f]+", value, re.I) else ""


def _key(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", value))


def _authors(container):
    result = []
    for author in _all(container, "t:author"):
        name = _find(author, "t:persName")
        family = _text(_find(name, "t:surname"))
        given = " ".join(_text(part) for part in _all(name, "t:forename"))
        label = " ".join(part for part in (given, family) if part) or _text(name)
        label = label or _text(_find(author, "t:orgName")) or _text(author)
        if label:
            result.append({"name": label, "family": family})
    return result


def _metadata(bibl):
    analytic = _find(bibl, "t:analytic")
    monogr = _find(bibl, "t:monogr")
    work = analytic if analytic is not None else monogr
    if work is None:
        work = bibl
    title = _text(_find(work, "t:title"))
    ids = _all(bibl, "t:idno") + (_all(work, "t:idno") if work is not bibl else [])
    dois = sorted({normalize_doi(_text(i)) for i in ids if i.get("type", "").casefold() == "doi"} - {""})
    date = _find(monogr, "t:imprint/t:date")
    if date is None:
        date = _find(bibl, "t:date")
    date_text = (date.get("when") or _text(date)) if date is not None else ""
    match = re.match(r"(\d{4})(?!\d)", date_text)
    return {
        "title": title, "authors": _authors(work), "doi": dois[0] if len(dois) == 1 else "",
        "doi_candidates": dois, "year": int(match.group(1)) if match else None,
        "venue": _text(_find(monogr, "t:title")) if analytic is not None else "",
    }


def _pages(coords, page_count):
    pages = set()
    for item in coords.split(";"):
        parts = item.split(",")
        if len(parts) != 5:
            continue
        try:
            page = int(parts[0])
            x, y, w, h = map(float, parts[1:])
        except ValueError:
            continue
        if 1 <= page <= page_count and all(0 <= v < float("inf") for v in (x, y, w, h)) and w and h:
            pages.add(page)
    return sorted(pages)


def parse_tei(data, page_count):
    if not data or len(data) > MAX_TEI_BYTES:
        raise ValueError("Empty TEI or exceeds the 32 MiB limit")
    try:
        root = fromstring(data, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except (ParseError, DefusedXmlException) as exc:
        raise ValueError("Invalid or unsafe TEI XML") from exc
    if root.tag != "{" + NS["t"] + "}TEI":
        raise ValueError("Expected a TEI document in the TEI namespace")
    header = _find(root, "t:teiHeader")
    if header is None:
        raise ValueError("TEI header missing")
    description = _find(header, "t:fileDesc")
    meta = _metadata(_find(description, "t:sourceDesc/t:biblStruct"))
    title_stmt = _find(description, "t:titleStmt")
    meta["title"] = meta["title"] or _text(_find(title_stmt, "t:title"))
    meta["authors"] = meta["authors"] or _authors(title_stmt)
    app = _find(header, "t:encodingDesc/t:appInfo/t:application")
    meta["producer"] = {"name": app.get("ident", ""), "version": app.get("version", "")} if app is not None else {}
    corrections = _all(header, "t:revisionDesc/t:change[@type='academic-knowledge-metadata']")
    if corrections:
        from .metadata import correction_info
        meta["correction"] = correction_info(_text(_find(corrections[-1], "t:note")))
    refs = []
    seen = set()
    body = _find(root, "t:text/t:body")
    for listing in _all(root, "t:text/t:back//t:listBibl"):
        for entry in list(listing):
            if entry.tag not in ("{" + NS["t"] + "}biblStruct", "{" + NS["t"] + "}bibl"):
                continue
            ref_id = entry.get(XML_ID) or f"unlabelled-{len(refs) + 1}"
            if ref_id in seen:
                raise ValueError(f"Duplicate TEI reference ID: {ref_id}")
            seen.add(ref_id)
            raw = _text(_find(entry, "t:note[@type='raw_reference']"))
            refs.append({"ref_id": ref_id, **_metadata(entry), "raw_reference": raw,
                         "parsed_text": _text(entry), "coords": entry.get("coords", "")})
    mentions = []
    if body is not None:
        parents = {child: parent for parent in body.iter() for child in parent}
        for ref in _all(body, ".//t:ref[@type='bibr']"):
            context = parents.get(ref)
            while context is not None and context.tag != "{" + NS["t"] + "}p":
                context = parents.get(context)
            targets = ref.get("target", "").split()
            coords = ref.get("coords", "")
            # Keep all targets, including unresolved/external ones; never invent a page.
            mentions.append({"label": _text(ref), "targets": targets,
                             "reference_ids": [t[1:] for t in targets if t.startswith("#") and t[1:] in seen],
                             "context": _text(context), "coords": coords,
                             "pdf_pages_reported": _pages(coords, page_count)})
    return meta, refs, mentions


class Bibliography:
    def __init__(self, library):
        self.library = library

    def ingest(self, document_id, data, source, *, expected_run_id=None):
        if source not in ("local_grobid", "supplied_tei"):
            raise ValueError("Invalid TEI provenance")
        document = self.library.get(document_id)
        if document is None:
            raise ValueError("Unknown document ID")
        meta, refs, mentions = parse_tei(data, document["page_count"])
        if meta.get('correction', {}).get('document_id', document_id) != document_id:
            raise ValueError("Correction provenance belongs to another PDF")
        digest = hashlib.sha256(data).hexdigest()
        with self.library.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if expected_run_id is not None:
                active = db.execute("SELECT run_id FROM bibliography_current WHERE document_id=?", (document_id,)).fetchone()
                if active is None or active[0] != expected_run_id:
                    raise ValueError("Bibliographic version changed; reload before applying corrections")
            key = (document_id, source, digest, PARSER_VERSION)
            row = db.execute("SELECT id FROM bibliography_runs WHERE document_id=? AND source=? AND tei_sha=? AND parser_version=?", key).fetchone()
            if row is None:
                run = db.execute("INSERT INTO bibliography_runs(document_id,source,tei_sha,parser_version,tei_xml,metadata_json) VALUES (?,?,?,?,?,?)", (*key, data, json.dumps(meta, ensure_ascii=False))).lastrowid
                db.executemany("INSERT INTO bibliography_refs VALUES (?,?,?,?)", [(run, r["ref_id"], i, json.dumps(r, ensure_ascii=False)) for i, r in enumerate(refs, 1)])
                db.executemany("INSERT INTO citation_mentions VALUES (?,?,?)", [(run, i, json.dumps(m, ensure_ascii=False)) for i, m in enumerate(mentions, 1)])
            else:
                run = row["id"]
            db.execute("INSERT INTO bibliography_current VALUES (?,?) ON CONFLICT(document_id) DO UPDATE SET run_id=excluded.run_id", (document_id, run))
        return {"document_id": document_id, "run_id": run, "source": source,
                "tei_sha": digest, "parser_version": PARSER_VERSION, "metadata": meta,
                "references": len(refs), "citation_mentions": len(mentions)}

    def correct_metadata(self, document_id, changes, *, expected_run_id, reviewer, note):
        from .metadata import corrected_tei
        if type(expected_run_id) is not int or expected_run_id < 1:
            raise ValueError("Provide the expected active bibliographic run ID")
        with self.library.connect() as db:
            row = db.execute("""SELECT r.* FROM bibliography_current c
                JOIN bibliography_runs r ON r.id=c.run_id WHERE c.document_id=?""", (document_id,)).fetchone()
        if row is None or row["id"] != expected_run_id:
            raise ValueError("Bibliographic version changed; reload before applying corrections")
        data = corrected_tei(row["tei_xml"], changes, document_id=document_id,
                             base_run=expected_run_id, reviewer=reviewer, note=note)
        return self.ingest(document_id, data, "supplied_tei", expected_run_id=expected_run_id)

    def read(self, document_id, run_id=None):
        with self.library.connect() as db:
            db.execute("BEGIN")
            run = db.execute("""SELECT r.id, r.source, r.tei_sha, r.parser_version, r.created_at, r.metadata_json
                FROM bibliography_current c JOIN bibliography_runs r ON r.id=c.run_id
                WHERE c.document_id=?""", (document_id,)).fetchone() if run_id is None else db.execute(
                "SELECT id,source,tei_sha,parser_version,created_at,metadata_json FROM bibliography_runs WHERE document_id=? AND id=?", (document_id, run_id)).fetchone()
            if run is None:
                return None
            refs = [json.loads(r[0]) for r in db.execute("SELECT metadata_json FROM bibliography_refs WHERE run_id=? ORDER BY ordinal", (run["id"],))]
            mentions = [json.loads(r[0]) for r in db.execute("SELECT mention_json FROM citation_mentions WHERE run_id=? ORDER BY ordinal", (run["id"],))]
        result = dict(run)
        result["metadata"] = json.loads(result.pop("metadata_json"))
        return {**result, "document_id": document_id, "references": refs, "citation_mentions": mentions}

    def history(self, document_id):
        with self.library.connect() as db:
            return [dict(r) for r in db.execute("""SELECT r.id AS run_id,r.source,r.tei_sha,r.parser_version,r.created_at,
                CASE WHEN c.run_id=r.id THEN 1 ELSE 0 END AS active FROM bibliography_runs r
                LEFT JOIN bibliography_current c ON c.document_id=r.document_id WHERE r.document_id=? ORDER BY r.id""", (document_id,))]

    def active_documents(self):
        """Return active metadata without loading all references or citation contexts."""
        with self.library.connect() as db:
            rows = db.execute("""SELECT c.document_id, c.run_id, d.title, r.metadata_json
                FROM bibliography_current c JOIN bibliography_runs r ON r.id=c.run_id
                JOIN documents d ON d.id=c.document_id ORDER BY d.title, d.id""").fetchall()
        return [{"document_id": row["document_id"], "run_id": row["run_id"],
                 "title": meta.get("title") or row["title"], "metadata": meta}
                for row in rows for meta in [json.loads(row["metadata_json"])]]

    def links(self):
        """Resolve against active extractions, not against filenames or PDF metadata guesses."""
        with self.library.connect() as db:
            db.execute("BEGIN")
            documents = [(r["document_id"], json.loads(r["metadata_json"])) for r in db.execute(
                "SELECT c.document_id,r.metadata_json FROM bibliography_current c JOIN bibliography_runs r ON r.id=c.run_id ORDER BY c.document_id")]
            refs = [(r["document_id"], r["run_id"], json.loads(r["metadata_json"])) for r in db.execute(
                "SELECT c.document_id,b.run_id,b.metadata_json FROM bibliography_current c JOIN bibliography_refs b ON b.run_id=c.run_id ORDER BY c.document_id,b.ordinal")]
        dois, titles = defaultdict(list), defaultdict(list)
        for doc, meta in documents:
            if meta["doi"]:
                dois[meta["doi"]].append((doc, meta))
            if _key(meta["title"]):
                titles[_key(meta["title"])].append((doc, meta))
        results = []
        for doc, run, ref in refs:
            targets = [(d, m) for d, m in dois.get(ref["doi"], []) if d != doc] if ref["doi"] else []
            method = "doi" if targets else "none"
            if not targets and len(ref["doi_candidates"]) <= 1:
                for d, m in titles.get(_key(ref["title"]), []):
                    if d == doc or len(m["doi_candidates"]) > 1 or (ref["doi"] and m["doi"] and ref["doi"] != m["doi"]):
                        continue
                    if ref["year"] is not None and m["year"] is not None and ref["year"] != m["year"]:
                        continue
                    rf = {_key(a["family"]) for a in ref["authors"]} - {""}
                    mf = {_key(a["family"]) for a in m["authors"]} - {""}
                    if rf and mf and not rf.intersection(mf):
                        continue
                    targets.append((d, m))
                if targets:
                    method = "title_candidate"
            status = ("unresolved" if not targets else "ambiguous" if len(targets) > 1 else
                      "doi_match" if method == "doi" else "candidate")
            results.append({"source_document_id": doc, "source_run_id": run, "ref_id": ref["ref_id"],
                            "reference_title": ref["title"], "status": status, "method": method,
                            "target_document_ids": sorted(d for d, _ in targets), "human_verified": False})
        return results
