"""Confirmed publication identities and corpus membership over existing PDF documents."""

import json
import re

from .bibliography import _key as bibliographic_key
from .metadata import text, validate_changes


SCHEMA = """
CREATE TABLE IF NOT EXISTS publications (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    year INTEGER CHECK (year BETWEEN 1000 AND 2999),
    doi TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS publication_catalog_ids (
    catalog TEXT NOT NULL,
    external_id TEXT NOT NULL,
    publication_id INTEGER NOT NULL REFERENCES publications(id),
    PRIMARY KEY (catalog, external_id)
);
CREATE INDEX IF NOT EXISTS publication_catalog_ids_by_publication
    ON publication_catalog_ids(publication_id);
CREATE TABLE IF NOT EXISTS publication_documents (
    document_id TEXT PRIMARY KEY NOT NULL REFERENCES documents(id),
    publication_id INTEGER NOT NULL REFERENCES publications(id)
);
CREATE INDEX IF NOT EXISTS publication_documents_by_publication
    ON publication_documents(publication_id);
CREATE TABLE IF NOT EXISTS corpora (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS corpus_publications (
    corpus_id INTEGER NOT NULL REFERENCES corpora(id),
    publication_id INTEGER NOT NULL REFERENCES publications(id),
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (corpus_id, publication_id)
);
"""


def _validated_manifest(manifest):
    if not isinstance(manifest, dict) or set(manifest) != {"catalog", "publications"}:
        raise ValueError("El lote debe contener catalog y publications")
    catalog = text(manifest["catalog"], 200)
    if not isinstance(manifest["publications"], list):
        raise ValueError("publications debe ser una lista")
    publications = {}
    for row in manifest["publications"]:
        if (not isinstance(row, dict) or not {"external_id", "title"} <= row.keys()
                or not row.keys() <= {"external_id", "title", "year", "doi", "documents"}):
            raise ValueError("Cada publicación requiere external_id y title, con year, doi y documents opcionales")
        external_id = text(row["external_id"], 200)
        if external_id in publications:
            raise ValueError(f"ID de catálogo repetido en el lote: {external_id}")
        metadata = validate_changes({key: row[key] for key in ("title", "year", "doi") if key in row})
        if not bibliographic_key(metadata["title"]):
            raise ValueError(f"Título bibliográfico inválido: {external_id}")
        documents = row.get("documents", [])
        if not isinstance(documents, list) or not all(isinstance(item, str) and re.fullmatch(r"[a-f0-9]{64}", item)
                                                     for item in documents):
            raise ValueError(f"documents debe contener IDs SHA-256 de PDF importados: {external_id}")
        publications[external_id] = (metadata["title"], metadata.get("year"), metadata.get("doi") or None,
                                     list(dict.fromkeys(documents)))
    return catalog, publications


def _resolve_publication(db, catalog, external_id, title, year, doi):
    matches = db.execute("""
        SELECT id, title, year, doi FROM publications
        WHERE doi = ? OR id = (
            SELECT publication_id FROM publication_catalog_ids WHERE catalog = ? AND external_id = ?
        )
    """, (doi, catalog, external_id)).fetchall()
    if len(matches) > 1:
        raise ValueError(f"El ID de catálogo y el DOI apuntan a publicaciones distintas: {external_id}")
    if not matches:
        return db.execute("INSERT INTO publications(title, year, doi) VALUES (?, ?, ?)", (title, year, doi)).lastrowid

    existing = matches[0]
    if (bibliographic_key(existing["title"]) != bibliographic_key(title)
            or (year is not None and existing["year"] not in (None, year))
            or (doi is not None and existing["doi"] not in (None, doi))):
        raise ValueError(f"Los metadatos contradicen la publicación registrada: {external_id}")
    if ((year is not None and existing["year"] is None) or (doi is not None and existing["doi"] is None)):
        db.execute("UPDATE publications SET year=coalesce(year, ?), doi=coalesce(doi, ?) WHERE id=?",
                   (year, doi, existing["id"]))
    return existing["id"]


def _link_document(db, publication, document):
    row = db.execute("""
        SELECT link.publication_id
        FROM documents d LEFT JOIN publication_documents link ON link.document_id = d.id
        WHERE d.id = ?
    """, (document,)).fetchone()
    if row is None:
        raise ValueError(f"El PDF no está importado en esta biblioteca: {document}")
    elif row["publication_id"] is None:
        db.execute("INSERT INTO publication_documents(document_id, publication_id) VALUES (?, ?)",
                   (document, publication))
    elif row["publication_id"] != publication:
        raise ValueError(f"El PDF ya pertenece a otra publicación: {document}")


def _read_corpus(db, corpus, year_from=None, year_to=None):
    selected = db.execute("SELECT id, name FROM corpora WHERE name = ?", (corpus,)).fetchone()
    if selected is None:
        raise ValueError(f"Corpus desconocido: {corpus}")

    rows = db.execute("""
        SELECT p.id, p.title, p.year, p.doi, m.added_at, d.id AS document_id, d.source_name
        FROM corpus_publications m JOIN publications p ON p.id = m.publication_id
        LEFT JOIN publication_documents l ON l.publication_id = p.id
        LEFT JOIN documents d ON d.id = l.document_id
        WHERE m.corpus_id = ? AND (? IS NULL OR p.year >= ?) AND (? IS NULL OR p.year <= ?)
        ORDER BY p.id, d.id
    """, (selected["id"], year_from, year_from, year_to, year_to))
    publications = {}
    for row in rows:
        publication = publications.setdefault(row["id"], {
            "id": row["id"], "title": row["title"], "year": row["year"], "doi": row["doi"],
            "added_at": row["added_at"], "documents": [], "catalog_ids": [],
        })
        if row["document_id"] is not None:
            publication["documents"].append({"id": row["document_id"], "source_name": row["source_name"]})

    for row in db.execute("""
        SELECT publication_id, catalog, external_id FROM publication_catalog_ids
        WHERE publication_id IN (SELECT value FROM json_each(?))
        ORDER BY catalog, external_id
    """, (json.dumps(list(publications)),)):
        publications[row["publication_id"]]["catalog_ids"].append({"catalog": row["catalog"], "id": row["external_id"]})

    with_documents = sum(bool(publication["documents"]) for publication in publications.values())
    return {"corpus": dict(selected), "year_from": year_from, "year_to": year_to,
            "summary": {"publications": len(publications), "with_documents": with_documents,
                        "without_documents": len(publications) - with_documents,
                        "documents": sum(len(publication["documents"]) for publication in publications.values())},
            "publications": list(publications.values())}


def apply_corpus(library, corpus, manifest):
    """Apply explicit catalog decisions together, preserving existing identities on retry."""
    corpus = text(corpus, 200)
    catalog, publications = _validated_manifest(manifest)
    with library.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO corpora(name) VALUES (?) ON CONFLICT(name) DO NOTHING", (corpus,))
        corpus_id = db.execute("SELECT id FROM corpora WHERE name = ?", (corpus,)).fetchone()["id"]
        for external_id, (title, year, doi, documents) in publications.items():
            publication = _resolve_publication(db, catalog, external_id, title, year, doi)
            db.execute("""
                INSERT INTO publication_catalog_ids(catalog, external_id, publication_id) VALUES (?, ?, ?)
                ON CONFLICT(catalog, external_id) DO NOTHING
            """, (catalog, external_id, publication))
            for document in documents:
                _link_document(db, publication, document)
            db.execute("""
                INSERT INTO corpus_publications(corpus_id, publication_id) VALUES (?, ?)
                ON CONFLICT(corpus_id, publication_id) DO NOTHING
            """, (corpus_id, publication))
        return _read_corpus(db, corpus)


def list_corpora(library):
    with library.connect() as db:
        return [row["name"] for row in db.execute("SELECT name FROM corpora ORDER BY name COLLATE NOCASE, name")]


def read_corpus(library, corpus, *, year_from=None, year_to=None):
    corpus = text(corpus, 200)
    for year in (year_from, year_to):
        if year is not None and (type(year) is not int or not 1000 <= year <= 2999):
            raise ValueError("Usa años de publicación entre 1000 y 2999")
    if year_from is not None and year_to is not None and year_from > year_to:
        raise ValueError("El año inicial debe ser anterior o igual al final")
    with library.connect() as db:
        db.execute("BEGIN")
        return _read_corpus(db, corpus, year_from, year_to)
