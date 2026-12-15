"""Explicit bibliographic corrections as derived TEI versions, never in-place edits."""

import hashlib
import json
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

from defusedxml.ElementTree import fromstring

FIELDS = {"title", "authors", "year", "doi", "venue"}


def text(value, limit, required=True):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f"Provide text of at most {limit} characters")
    if any(ord(c) < 32 and c not in '\n\r\t' for c in value):
        raise ValueError("Control characters are not allowed")
    return ' '.join(value.split())


def validate_changes(changes):
    from .bibliography import normalize_doi
    if not isinstance(changes, dict) or not changes or not set(changes) <= FIELDS:
        raise ValueError("Use only title, authors, year, doi and venue")
    result = {}
    for field, value in changes.items():
        if field in ('title', 'venue'):
            result[field] = text(value, 2000, field == 'title')
        elif field == 'year':
            if value is not None and (type(value) is not int or not 1000 <= value <= 2999):
                raise ValueError("Year must be an integer from 1000 to 2999, or null")
            result[field] = value
        elif field == 'doi':
            raw = '' if value is None else text(value, 500, False)
            result[field] = normalize_doi(raw)
            if raw and not result[field]:
                raise ValueError("Invalid DOI")
        else:
            if not isinstance(value, list) or len(value) > 100:
                raise ValueError("Provide at most 100 authors")
            result[field] = []
            for author in value:
                if not isinstance(author, dict) or set(author) != {'given', 'family'}:
                    raise ValueError("Each author requires given and family")
                author = {key: text(part, 300, False) for key, part in author.items()}
                if not any(author.values()):
                    raise ValueError("Author name cannot be empty")
                result[field].append(author)
    return result


def correction_info(raw):
    if len(raw) > 100000:
        raise ValueError("Oversized correction provenance")
    info = json.loads(raw)
    if not isinstance(info, dict) or set(info) != {'version', 'document_id', 'base_run', 'base_tei_sha', 'reviewer', 'note', 'changed_at', 'changes'}:
        raise ValueError("Invalid correction provenance")
    if type(info['version']) is not int or info['version'] != 1 or type(info['base_run']) is not int or info['base_run'] < 1:
        raise ValueError("Invalid correction base version")
    import re
    if any(not isinstance(info[key], str) or not re.fullmatch('[0-9a-f]{64}', info[key])
           for key in ('document_id', 'base_tei_sha')):
        raise ValueError("Invalid correction source hashes")
    text(info['reviewer'], 200)
    text(info['note'], 4000)
    changed_at = datetime.fromisoformat(text(info['changed_at'], 100))
    if changed_at.tzinfo is None:
        raise ValueError("Correction timestamp requires a timezone")
    validate_changes(info['changes'])
    return info


def corrected_tei(data, changes, *, document_id, base_run, reviewer, note):
    from .bibliography import NS, MAX_TEI_BYTES, _find, _metadata, _authors, _text, parse_tei
    changes = validate_changes(changes)
    reviewer, note = text(reviewer, 200), text(note, 4000)
    # Validate size, namespace, references and XML safety before editing.
    original_meta, _, _ = parse_tei(data, 1)
    root = fromstring(data, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    tag = lambda name: '{' + NS['t'] + '}' + name

    def child(parent, name):
        found = parent.find(tag(name))
        return found if found is not None else ET.SubElement(parent, tag(name))

    header = _find(root, 't:teiHeader')
    description = child(header, 'fileDesc')
    title_stmt = _find(description, 't:titleStmt')
    if title_stmt is None and ({'title', 'authors'} & changes.keys()):
        title_stmt = ET.Element(tag('titleStmt'))
        description.insert(0, title_stmt)
    bibl = child(child(description, 'sourceDesc'), 'biblStruct')
    analytic, monogr = _find(bibl, 't:analytic'), _find(bibl, 't:monogr')
    work = analytic if analytic is not None else monogr
    if work is None:
        work = child(bibl, 'analytic')
    before = original_meta
    if 'title' in changes:
        for container in (work, title_stmt):
            for node in list(container.findall(tag('title'))):
                container.remove(node)
            ET.SubElement(container, tag('title')).text = changes['title']
    if 'authors' in changes:
        for container in (work, title_stmt):
            for node in list(container.findall(tag('author'))):
                container.remove(node)
            for author in changes['authors']:
                name = ET.SubElement(ET.SubElement(container, tag('author')), tag('persName'))
                for field, element in [('given', 'forename'), ('family', 'surname')]:
                    if author[field]:
                        ET.SubElement(name, tag(element)).text = author[field]
    if 'year' in changes:
        imprint = child(child(bibl, 'monogr'), 'imprint')
        for node in list(imprint.findall(tag('date'))):
            imprint.remove(node)
        value = changes['year']
        if value is not None:
            ET.SubElement(imprint, tag('date'), {'when': str(value)}).text = str(value)
        # Remove the parser's fallback date when explicitly clearing the year.
        for node in list(bibl.findall(tag('date'))):
            bibl.remove(node)
    if 'doi' in changes:
        for container in (bibl, work):
            for node in list(container.findall(tag('idno'))):
                if node.get('type', '').casefold() == 'doi':
                    container.remove(node)
        if changes['doi']:
            ET.SubElement(bibl, tag('idno'), {'type': 'DOI'}).text = changes['doi']
    if 'venue' in changes:
        if analytic is None and changes['venue']:
            raise ValueError("Venue requires an article-level analytic element")
        monogr = child(bibl, 'monogr')
        if monogr is not work:
            for node in list(monogr.findall(tag('title'))):
                monogr.remove(node)
            if changes['venue']:
                ET.SubElement(monogr, tag('title')).text = changes['venue']
    after = _metadata(bibl)
    after['title'] = after['title'] or _text(_find(title_stmt, 't:title'))
    after['authors'] = after['authors'] or _authors(title_stmt)
    if all(before[field] == after[field] for field in FIELDS):
        raise ValueError("The correction does not change any metadata")
    info = {'version': 1, 'document_id': document_id, 'base_run': base_run,
            'base_tei_sha': hashlib.sha256(data).hexdigest(), 'reviewer': reviewer,
            'note': note, 'changed_at': datetime.now(timezone.utc).isoformat(), 'changes': changes}
    change = ET.SubElement(child(header, 'revisionDesc'), tag('change'),
                           {'type': 'academic-knowledge-metadata', 'when': info['changed_at']})
    ET.SubElement(change, tag('note')).text = json.dumps(info, ensure_ascii=False)
    result = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    if len(result) > MAX_TEI_BYTES:
        raise ValueError("Corrected TEI exceeds size limit")
    return result
