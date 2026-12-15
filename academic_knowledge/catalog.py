"""Diagnose an XLSX catalog against local PDF originals without importing."""

import hashlib
import io
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date, time, timedelta
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .bibliography import _key as bibliographic_key
from .bibliography import normalize_doi
from .ingest import discover, read_pdf_bytes
from .store import SCHEMA_VERSION


COLUMN_NAMES = {
    "id": {"id", "id publicacion", "publication id", "catalog id"},
    "title": {"titulo", "titulo del articulo", "title", "article title"},
    "year": {"ano", "ano de publicacion", "year", "publication year"},
    "doi": {"doi"},
    "filename": {"archivo asociado", "archivo", "nombre de archivo", "pdf", "file", "filename"},
}


def _column_map(cells):
    columns = {}
    for cell in cells:
        label = bibliographic_key(str(cell.value or ""))
        for field, names in COLUMN_NAMES.items():
            if label in names:
                if field in columns:
                    raise ValueError(f"Hay más de una columna para {field} en la fila {cell.row}")
                columns[field] = cell.column - 1
    return columns


def _catalog_row(cells, headers, columns, number):
    original = {}
    for column, cell in enumerate(cells, 1):
        value = cell.value
        if value is None or value == "":
            continue
        if isinstance(value, (date, time)):
            value = value.isoformat()
        elif isinstance(value, timedelta):
            value = str(value)
        elif cell.data_type == "f" and not isinstance(value, str):
            value = {**dict(value), "text": getattr(value, "text", None)}
        original[cell.coordinate] = {"header": headers[column - 1] if column <= len(headers) else "", "value": value}
    if not original:
        return None

    fields = {name: str(cells[index].value).strip() if index < len(cells) and cells[index].value is not None else ""
              for name, index in columns.items()}
    invalid_types = {"f": "Fórmula", "e": "Error de Excel"}
    errors = [f"{invalid_types[cells[index].data_type]} en {cells[index].coordinate}" for index in columns.values()
              if index < len(cells) and cells[index].data_type in invalid_types]
    title = fields["title"]
    doi = normalize_doi(fields.get("doi", ""))
    year_text = fields.get("year", "")
    year = int(year_text) if re.fullmatch(r"[1-2][0-9]{3}", year_text) else None
    if not bibliographic_key(title):
        errors.append("Falta un título válido")
    if fields.get("doi") and not doi:
        errors.append("DOI inválido")
    if year_text and year is None:
        errors.append("Año de publicación inválido")
    return {"row": number, "id": fields.get("id", ""), "title": title, "doi": doi, "year": year,
            "filename": fields.get("filename", ""), "original": original, "errors": errors}


def _read_catalog(path, sheet, header_row):
    try:
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError as exc:
        raise RuntimeError("Instala la opción catalog de Academic Knowledge para leer XLSX: pip install '.[catalog]'") from exc

    if path.suffix.casefold() != ".xlsx":
        raise ValueError("El catálogo debe tener formato XLSX")
    if header_row is not None and header_row < 1:
        raise ValueError("--header-row debe ser un número de fila positivo")
    try:
        with closing(load_workbook(path, read_only=True, data_only=False, keep_links=False)) as workbook:
            if sheet is None:
                if "Publicaciones" in workbook.sheetnames:
                    sheet = "Publicaciones"
                elif len(workbook.sheetnames) == 1:
                    sheet = workbook.sheetnames[0]
                else:
                    raise ValueError("Indica la hoja del catálogo con --sheet")
            if sheet not in workbook.sheetnames:
                raise ValueError(f"La hoja {sheet!r} no existe")
            worksheet = workbook[sheet]
            start = header_row or 1
            end = header_row or min(25, worksheet.max_row or 25)
            for number, cells in enumerate(worksheet.iter_rows(min_row=start, max_row=end), start):
                if not any(bibliographic_key(str(cell.value or "")) in COLUMN_NAMES["title"] for cell in cells):
                    continue
                headers = [str(cell.value or "").strip() for cell in cells]
                columns = _column_map(cells)
                rows = [_catalog_row(row, headers, columns, index)
                        for index, row in enumerate(worksheet.iter_rows(min_row=number + 1), number + 1)]
                return {"path": str(path), "sheet": sheet, "header_row": number}, [row for row in rows if row is not None]
            raise ValueError("No se encontró una cabecera con Título o Title; comprueba --sheet y --header-row")
    except (BadZipFile, InvalidFileException, KeyError, ParseError) as exc:
        raise ValueError(f"No se pudo leer el catálogo XLSX: {exc}") from exc


@dataclass(frozen=True)
class PdfCopy:
    path: Path
    sha256: str
    filename: str
    title: str = ""
    dois: tuple[str, ...] = ()
    year: int | None = None
    run_id: int | None = None


def _loose_pdf(path):
    data = read_pdf_bytes(path)
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted or not reader.pages:
        raise ValueError("PDF cifrado o sin páginas")
    meta = reader.metadata or {}
    doi = normalize_doi(str(meta.get("/DOI") or meta.get("/doi") or ""))
    year = re.fullmatch(r"[1-2][0-9]{3}", str(meta.get("/Year") or ""))
    return PdfCopy(path, hashlib.sha256(data).hexdigest(), path.name, str(meta.get("/Title") or ""),
                   (doi,) if doi else (), int(year.group()) if year else None)


def _library_records(root):
    uri = (root / "library.sqlite3").resolve().as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in range(1, SCHEMA_VERSION + 1):
                raise ValueError(f"Esquema de biblioteca no admitido: {version}")
            if version == 1:
                return db.execute("""SELECT id, source_name, title, NULL AS run_id, '{}' AS metadata
                                     FROM documents ORDER BY id""").fetchall()
            return db.execute("""SELECT d.id, d.source_name, d.title, c.run_id, r.metadata_json AS metadata
                                 FROM documents d LEFT JOIN bibliography_current c ON c.document_id = d.id
                                 LEFT JOIN bibliography_runs r ON r.id = c.run_id ORDER BY d.id""").fetchall()
    except sqlite3.Error as exc:
        raise ValueError(f"No se pudo leer la biblioteca existente: {exc}") from exc


def _inventory(pdf_paths, library_root):
    files = defaultdict(list)
    errors = []
    for path in sorted({path.resolve() for path in discover(pdf_paths)}):
        try:
            copy = _loose_pdf(path)
            files[copy.sha256].append(copy)
        except (OSError, ValueError, PdfReadError, NotImplementedError) as exc:
            errors.append({"path": str(path), "error": str(exc)})
    if library_root is not None:
        for record in _library_records(library_root):
            digest = record["id"]
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                errors.append({"document_id": digest, "error": "Identificador de archivo inválido"})
                continue
            path = (library_root / "objects" / f"{digest}.pdf").resolve()
            try:
                if hashlib.sha256(read_pdf_bytes(path)).hexdigest() != digest:
                    raise ValueError("La copia en la biblioteca no coincide con su SHA-256")
                meta = json.loads(record["metadata"] or "{}")
                dois = tuple(sorted(set(meta.get("doi_candidates", [])) | ({meta["doi"]} if meta.get("doi") else set())))
                files[digest].append(PdfCopy(path, digest, record["source_name"], meta.get("title") or record["title"],
                                            dois, meta.get("year"), record["run_id"]))
            except (OSError, ValueError) as exc:
                errors.append({"path": str(path), "document_id": digest, "error": str(exc)})
    return files, errors


def _filename(value):
    return value.replace("\\", "/").rsplit("/", 1)[-1].casefold()


def _describe_pdf(digest, copies):
    meta = next((copy for copy in copies if copy.run_id is not None), copies[0])
    return {"sha256": digest, "paths": sorted({str(copy.path) for copy in copies}),
            "filenames": sorted({copy.filename for copy in copies}), "bibliography_run": meta.run_id,
            "title": meta.title, "dois": list(meta.dois), "year": meta.year}


def _candidates(row, pdfs):
    filename = _filename(row["filename"])
    title = bibliographic_key(row["title"])
    candidates = []
    for pdf in pdfs:
        reasons = []
        if row["doi"] and row["doi"] in pdf["dois"]:
            reasons.append("doi")
        if filename and any(filename == _filename(name) for name in pdf["filenames"]):
            reasons.append("filename")
        if title == bibliographic_key(pdf["title"]):
            reasons.append("title")
        if not reasons:
            continue
        conflicts = []
        if len(pdf["dois"]) > 1 or (row["doi"] and pdf["dois"] and "doi" not in reasons):
            conflicts.append("doi")
        if row["year"] is not None and pdf["year"] is not None and row["year"] != pdf["year"]:
            conflicts.append("year")
        candidates.append({"sha256": pdf["sha256"], "reasons": reasons, "conflicts": conflicts})
    return candidates


def _status(candidates, inventory_checked):
    if not candidates:
        return "missing_pdf" if inventory_checked else "not_checked"
    valid = [candidate for candidate in candidates if not candidate["conflicts"]]
    exact = [candidate for candidate in valid if "doi" in candidate["reasons"]]
    if len(exact) > 1:
        return "ambiguous"
    if exact:
        if any("filename" in candidate["reasons"] and candidate != exact[0] for candidate in candidates):
            return "conflict"
        return "doi_match"
    if any("filename" in candidate["reasons"] and candidate["conflicts"] for candidate in candidates):
        return "conflict"
    if len(valid) > 1:
        return "ambiguous"
    return "candidate" if valid else "conflict"


def _duplicate_rows(rows):
    groups = []
    for field in ("id", "doi"):
        by_value = defaultdict(list)
        for row in rows:
            if row[field]:
                by_value[row[field].casefold()].append(row["row"])
        groups.extend({"field": field, "value": value, "rows": numbers}
                      for value, numbers in sorted(by_value.items()) if len(numbers) > 1)
    return groups


def diagnose(workbook, *, sheet=None, header_row=None, pdf_paths=(), library_root=None):
    source, rows = _read_catalog(workbook, sheet, header_row)
    files, file_errors = _inventory(pdf_paths, library_root)
    pdfs = [_describe_pdf(digest, copies) for digest, copies in sorted(files.items())]
    inventory_checked = bool(pdf_paths) or library_root is not None
    referenced = set()
    for row in rows:
        candidates = [] if row["errors"] else _candidates(row, pdfs)
        referenced.update(candidate["sha256"] for candidate in candidates)
        row["candidates"] = candidates
        row["status"] = "invalid" if row["errors"] else _status(candidates, inventory_checked)

    statuses = Counter(row["status"] for row in rows)
    return {
        "catalog": source, "inventory_checked": inventory_checked, "read_only": True, "human_verified": False,
        "summary": {"catalog_rows": len(rows), "invalid_rows": statuses["invalid"], "statuses": dict(statuses),
                    "distinct_dois": len({row["doi"] for row in rows if row["doi"] and not row["errors"]}),
                    "unique_pdfs": len(pdfs), "pdf_copies": sum(len(pdf["paths"]) for pdf in pdfs),
                    "duplicate_pdf_groups": sum(len(pdf["paths"]) > 1 for pdf in pdfs),
                    "file_errors": len(file_errors)},
        "rows": rows, "duplicate_catalog_keys": _duplicate_rows(rows), "pdfs": pdfs,
        "pdfs_without_catalog_signal": sorted(files.keys() - referenced), "file_errors": file_errors,
    }
