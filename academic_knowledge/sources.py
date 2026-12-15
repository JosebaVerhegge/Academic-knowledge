"""Exact, immutable passage snapshots shared by retrieval and evidence capture."""

import re
from dataclasses import asdict, dataclass

from .projects import digest

SHA = re.compile(r'[0-9a-f]{64}')


@dataclass(frozen=True)
class PassageSource:
    document_id: str
    page_number: int
    start_char: int
    end_char: int
    page_sha: str
    quote: str

    def as_dict(self):
        return asdict(self)


def browser_quote(text, quote):
    """Map a textarea's normalized line endings back to the original passage."""
    quote = quote.replace('\r\n', '\n').replace('\r', '\n')
    normalized = re.sub(r'\r\n?', '\n', text)
    start = normalized.find(quote)
    if start < 0 or normalized.find(quote, start + 1) >= 0:
        raise ValueError('Quote must occur exactly once; select more context or specify its offset')
    if '\r' in text:
        offsets = [m.start() for m in re.finditer(r'\r\n|[\s\S]', text)] + [len(text)]
        return text[offsets[start]:offsets[start + len(quote)]], offsets[start]
    return quote, start


def capture(db, document, page, quote, start, expected_sha, *, max_chars=12000, browser_text=False):
    if not isinstance(document,str) or not SHA.fullmatch(document) or type(page) is not int or page < 1:
        raise ValueError('Documento o página de origen no válidos.')
    if not isinstance(expected_sha,str) or not SHA.fullmatch(expected_sha):
        raise ValueError('Falta la versión del texto. Recarga la página.')
    if not isinstance(quote,str) or not quote.strip() or len(quote) > max_chars:
        raise ValueError('Selecciona un fragmento de entre 1 y ' + str(max_chars) + ' caracteres.')
    row = db.execute('SELECT text FROM pages WHERE document_id=? AND page_number=?',(document,page)).fetchone()
    if row is None:
        raise ValueError('La página de origen ya no está disponible.')
    text = row[0]
    if digest(text) != expected_sha:
        raise ValueError('El texto ha cambiado. Recarga la página y vuelve a seleccionar el fragmento.')
    if browser_text:
        try:
            quote, start = browser_quote(text, quote)
        except ValueError as exc:
            raise ValueError('El fragmento no aparece o se repite. Copia una cita literal con más contexto.') from exc
        if len(quote) > max_chars:
            raise ValueError('El fragmento supera el límite de caracteres.')
    if start is None:
        start = text.find(quote)
        if start < 0 or text.find(quote,start+1) >= 0:
            raise ValueError('El fragmento no aparece o se repite. Selecciónalo directamente en la página.')
    if type(start) is not int or start < 0 or text[start:start+len(quote)] != quote:
        raise ValueError('El fragmento no coincide con su posición en la página. Vuelve a seleccionarlo.')
    return PassageSource(document,page,start,start+len(quote),expected_sha,quote)


def assert_current(db, source):
    if not isinstance(source,PassageSource):
        raise ValueError('Fuente de origen no válida.')
    current = capture(db,source.document_id,source.page_number,source.quote,source.start_char,source.page_sha)
    if current != source:
        raise ValueError('La fuente ha cambiado. Vuelve a buscar las conexiones.')
