"""Conservative extraction diagnostics and versioned, deterministic digit repair."""

import json
import re

from .projects import clean, digest

DIGITS = dict(zip(('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'), '0123456789'))
GLYPH = re.compile(r'/(' + '|'.join(DIGITS) + r')\.tnum([A-Za-z])?')
RULE = 'named-tabular-digits/2'


def repair(text):
    # Superscript markers sometimes abut the following word in extracted text.
    return GLYPH.sub(lambda m: DIGITS[m[1]] + (' ' + m[2] if m[2] else ''), text)


def issues(text):
    result = []
    if not text.strip():
        result.append('Sin texto: comprobar si está en blanco o necesita OCR')
    if re.search(r'/[A-Za-z]+\.tnum', text):
        result.append('Cifras representadas como nombres de glifos')
    if '\ufffd' in text or '\x00' in text:
        result.append('Caracteres ilegibles en la extracción')
    return result


class TextQuality:
    def __init__(self, library):
        self.library = library

    def scan(self, document=None):
        with self.library.connect() as db:
            return [{**dict(r), 'issues': problems, 'repairable': repair(r['text']) != r['text']}
                for r in db.execute('SELECT p.*,d.title FROM pages p JOIN documents d ON d.id=p.document_id WHERE (? IS NULL OR d.id=?) ORDER BY d.id,p.page_number', (document, document))
                if (problems := issues(r['text']))]

    def preview(self, document):
        with self.library.connect() as db:
            pages = [dict(r) for r in db.execute('SELECT * FROM pages WHERE document_id=? ORDER BY page_number', (document,))]
            if not pages:
                raise ValueError('Documento no encontrado')
            changes = [{**r, 'after_text': repair(r['text'])} for r in pages if repair(r['text']) != r['text']]
            affected = [r['page_number'] for r in changes]
            evidence = sum(r[0] in affected for r in db.execute('SELECT page_number FROM research_evidence WHERE document_id=?', (document,)))
        return {'sha': digest(json.dumps([(p['id'], p['text']) for p in pages], ensure_ascii=False)), 'changes': changes, 'affected_evidence': evidence}

    def apply(self, document, expected_sha, reviewer, note):
        reviewer, note = clean(reviewer, 200), clean(note, 4000)
        # A document-wide optimistic check and all page updates share one transaction.
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            pages = [dict(r) for r in db.execute('SELECT * FROM pages WHERE document_id=? ORDER BY page_number', (document,))]
            sha = digest(json.dumps([(p['id'], p['text']) for p in pages], ensure_ascii=False))
            if not pages or sha != expected_sha:
                raise ValueError('El texto ha cambiado. Recarga la vista previa.')
            changed = 0
            for page in pages:
                after = repair(page['text'])
                if after == page['text']:
                    continue
                db.execute('''INSERT INTO text_revisions(page_id,before_text,after_text,before_sha,after_sha,rule,reviewer,note)
                    VALUES (?,?,?,?,?,?,?,?)''', (page['id'], page['text'], after, digest(page['text']), digest(after), RULE, reviewer, note))
                db.execute('UPDATE pages SET text=? WHERE id=?', (after, page['id']))
                changed += 1
            if not changed:
                raise ValueError('No hay cifras reparables en este documento')
        return changed

    def history(self, document):
        with self.library.connect() as db:
            return [dict(r) for r in db.execute('''SELECT t.*,p.page_number FROM text_revisions t JOIN pages p ON p.id=t.page_id
                WHERE p.document_id=? ORDER BY t.id DESC''', (document,))]
