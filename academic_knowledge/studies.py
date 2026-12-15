"""Versioned study records with evidence tied to individual fields."""

import json
import re

from .projects import digest
from .sources import capture

FIELDS = {
    'population': 'Población',
    'method': 'Metodología',
    'finding': 'Resultado principal',
}
ORIGINS = {'manual': 'Manual', 'codex': 'Propuesta de Codex'}
FORMAT_VERSION = 1
VALUE_LIMIT = 2000
QUOTE_LIMIT = 4000

SCHEMA = """
CREATE TABLE IF NOT EXISTS studies (
    id INTEGER PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id)
);
CREATE INDEX IF NOT EXISTS studies_by_document ON studies(document_id);
CREATE TABLE IF NOT EXISTS study_revisions (
    study_id INTEGER NOT NULL REFERENCES studies(id),
    revision INTEGER NOT NULL CHECK (revision > 0),
    request_key TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('manual', 'codex')),
    fields_json TEXT NOT NULL CHECK (json_valid(fields_json)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (study_id, revision)
);
"""


def template(document):
    return {
        'version': FORMAT_VERSION,
        'document_id': document,
        'label': '',
        'fields': {key: {'value': '', 'page': None, 'quote': ''} for key in FIELDS},
    }


def _unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('La propuesta repite un campo.')
    return result


def decode_proposal(document, raw):
    try:
        proposal = json.loads(raw, object_pairs_hook=_unique_pairs)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('Pega una propuesta JSON con el formato de la plantilla.') from exc
    if not isinstance(proposal, dict) or set(proposal) != set(template(document)):
        raise ValueError('La propuesta no sigue el formato de la plantilla.')
    if type(proposal['version']) is not int or proposal['version'] != FORMAT_VERSION:
        raise ValueError('La versión de la plantilla no es compatible.')
    if proposal['document_id'] != document:
        raise ValueError('La propuesta pertenece a otro PDF.')
    fields = proposal['fields']
    if not isinstance(fields, dict) or set(fields) != set(FIELDS) or any(
        value is not None and (not isinstance(value, dict) or set(value) != {'value', 'page', 'quote'})
        for value in fields.values()
    ):
        raise ValueError('Cada campo de la propuesta debe incluir valor, página y cita, o quedar pendiente con null.')
    return proposal['label'], fields


def _validate_fields(db, document, fields):
    if not isinstance(fields, dict) or set(fields) != set(FIELDS):
        raise ValueError('La ficha debe incluir los tres campos de la plantilla. Usa valores vacíos para los pendientes.')
    result = {}
    for key, label in FIELDS.items():
        entry = fields[key]
        if entry is None:
            result[key] = None
            continue
        if not isinstance(entry, dict) or not {'value', 'page', 'quote'} <= entry.keys() <= {'value', 'page', 'quote', 'page_sha'}:
            raise ValueError(f'{label} debe incluir valor, página y cita.')
        value, page, quote = entry['value'], entry['page'], entry['quote']
        if not isinstance(value, str) or not isinstance(quote, str) or len(value) > VALUE_LIMIT or len(quote) > QUOTE_LIMIT:
            raise ValueError(f'{label} admite hasta {VALUE_LIMIT} caracteres de valor y {QUOTE_LIMIT} de cita.')
        if not value.strip() and page is None and not quote.strip():
            result[key] = None
            continue
        if not value.strip() or type(page) is not int or page < 1 or not quote.strip():
            raise ValueError(f'Completa el valor, la página y la cita de {label.lower()}.')
        row = db.execute('SELECT text FROM pages WHERE document_id=? AND page_number=?', (document, page)).fetchone()
        if row is None:
            raise ValueError(f'La página indicada para {label.lower()} no existe en el PDF.')
        page_sha = entry.get('page_sha') or digest(row['text'])
        try:
            source = capture(db, document, page, quote, None, page_sha, max_chars=QUOTE_LIMIT, browser_text=True)
        except ValueError as exc:
            raise ValueError(f'{label}. {exc}') from exc
        result[key] = {'value': value.strip(), 'source': source.as_dict()}
    if not any(result.values()):
        raise ValueError('Completa al menos un campo con una cita del PDF.')
    return result


def _required(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ValueError(f'Indica {label} con un máximo de 200 caracteres.')
    return value.strip()


class Studies:
    def __init__(self, library):
        self.library = library

    def preview(self, document, label, fields):
        label = _required(label, 'un nombre para el estudio')
        with self.library.connect() as db:
            db.execute('BEGIN')
            return label, _validate_fields(db, document, fields)

    def save(self, document, label, fields, reviewer, origin, request_key, *, study=None, revision=0):
        label = _required(label, 'un nombre para el estudio')
        reviewer = _required(reviewer, 'quién ha revisado la ficha')
        if origin not in ORIGINS or not re.fullmatch(r'[0-9a-f]{32}', request_key):
            raise ValueError('Formulario de estudio no válido. Recarga la ficha.')
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            data = json.dumps(_validate_fields(db, document, fields), ensure_ascii=False)
            previous = db.execute('''SELECT s.document_id, r.study_id, r.revision, r.label, r.reviewer,
                r.origin, r.fields_json FROM study_revisions r JOIN studies s ON s.id=r.study_id
                WHERE r.request_key=?''', (request_key,)).fetchone()
            if previous:
                previous_content = (previous['label'], previous['reviewer'], previous['origin'], previous['fields_json'])
                if (previous['document_id'] != document or (study is not None and previous['study_id'] != study)
                        or previous['revision'] != revision + 1 or previous_content != (label, reviewer, origin, data)):
                    raise ValueError('El formulario ya se guardó con otros datos. Recarga la ficha.')
                return previous['study_id']
            if study is None and revision == 0:
                study = db.execute('INSERT INTO studies(document_id) VALUES (?)', (document,)).lastrowid
            else:
                current = db.execute('''SELECT max(r.revision) FROM studies s JOIN study_revisions r ON r.study_id=s.id
                    WHERE s.id=? AND s.document_id=?''', (study, document)).fetchone()[0]
                if current is None or current != revision:
                    raise ValueError('La ficha ha cambiado o pertenece a otro PDF. Recarga antes de guardar.')
            db.execute('''INSERT INTO study_revisions(study_id,revision,request_key,label,reviewer,origin,fields_json)
                VALUES (?,?,?,?,?,?,?)''', (study, revision + 1, request_key, label, reviewer, origin, data))
            return study

    def list(self, document):
        with self.library.connect() as db:
            db.execute('BEGIN')
            rows = db.execute('''SELECT s.id, s.document_id, r.revision, r.label, r.reviewer, r.origin,
                r.fields_json, r.created_at FROM studies s JOIN study_revisions r ON r.study_id=s.id
                WHERE s.document_id=? OR s.document_id IN (
                    SELECT sibling.document_id FROM publication_documents original
                    JOIN publication_documents sibling USING(publication_id) WHERE original.document_id=?
                ) ORDER BY s.id DESC, r.revision DESC''', (document, document))
            studies = {}
            page_digests = {}
            for row in rows:
                record = dict(row)
                record['fields'] = json.loads(record.pop('fields_json'))
                for field in filter(None, record['fields'].values()):
                    source = field['source']
                    key = (source['document_id'], source['page_number'])
                    if key not in page_digests:
                        current = db.execute('SELECT text FROM pages WHERE document_id=? AND page_number=?', key).fetchone()
                        page_digests[key] = digest(current['text']) if current else None
                    field['stale'] = page_digests[key] != source['page_sha']
                studies.setdefault(record['id'], []).append(record)
            return list(studies.values())
