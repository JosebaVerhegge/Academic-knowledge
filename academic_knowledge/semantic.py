"""Optional offline embeddings and page-grounded retrieval for the pilot corpus."""

import hashlib
import heapq
import importlib.metadata
import json
import math
import os
import re
import struct
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS semantic_pages (
    model_key TEXT NOT NULL,
    page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    PRIMARY KEY (model_key, page_id)
);
CREATE TABLE IF NOT EXISTS semantic_chunks (
    model_key TEXT NOT NULL,
    page_id INTEGER NOT NULL,
    start_char INTEGER NOT NULL CHECK (start_char >= 0),
    end_char INTEGER NOT NULL CHECK (end_char > start_char),
    vector BLOB NOT NULL,
    PRIMARY KEY (model_key, page_id, start_char),
    FOREIGN KEY (model_key, page_id) REFERENCES semantic_pages(model_key, page_id) ON DELETE CASCADE
);
CREATE TRIGGER IF NOT EXISTS semantic_invalidate AFTER UPDATE OF text ON pages
WHEN old.text IS NOT new.text BEGIN
    DELETE FROM semantic_pages WHERE page_id=new.id;
END;
"""


def _unit(values, dimension):
    vector = tuple(float(v) for v in values)
    if len(vector) != dimension or not all(math.isfinite(v) for v in vector):
        raise ValueError("Invalid embedding dimension or non-finite value")
    norm = math.hypot(*vector)
    if not norm or not math.isfinite(norm):
        raise ValueError("Zero embedding")
    return tuple(v / norm for v in vector)


def _dot(a, b):
    return max(-1.0, min(1.0, math.fsum(x*y for x, y in zip(a, b))))


def passages(text, fits):
    """Return exact half-open offsets into a single extracted PDF page."""
    start = 0
    while start < len(text):
        end = min(start + 1200, len(text))
        while not fits(text[start:end]):
            if end - start <= 1:
                raise ValueError("Passage cannot fit model token limit")
            end = start + (end - start) // 2
        if end < len(text):
            boundary = text.rfind(" ", start + (end-start)//2, end)
            if boundary > start:
                end = boundary + 1
        if text[start:end].strip():
            yield start, end
        if end == len(text):
            break
        start = end - min(200, (end-start)//4)


def reference_ranges(rows):
    """Conservative retrieval filter for explicit late bibliography headings.

    Original text/indexes remain untouched. Appendices reopen the body range.
    Headings must occupy a line; ordinary mentions of references do not count.
    """
    heading = re.compile(r'^\s*(?:(?:\d+[.)]?\s+)?(?:references|referencias(?: bibliogr[aá]ficas)?|refer[eê]ncias(?: bibliogr[aá]ficas)?|bibliograf[ií]a|bibliography)|(?:appendix|appendices|anexo|anexos|ap[eé]ndice|ap[eé]ndices)(?:\s+[A-Z0-9]+)?)\s*[:.]?\s*$',re.I|re.M)
    appendix = re.compile(r'^(?:append|anex|ap[eé]nd)',re.I)
    ranges, active = {}, {}
    for row in rows:
        document,page,text,total = row['document_id'],row['page_number'],row['text'],row['page_count']
        in_references = active.get(document,False)
        start = 0 if in_references else None
        spans = []
        for match in heading.finditer(text):
            label = match.group().strip()
            if appendix.match(label):
                if start is not None:
                    spans.append((start,match.start()))
                start = None; in_references = False
            elif page >= max(2,math.ceil(total/2)) and not in_references:
                start = match.start(); in_references = True
        if start is not None:
            spans.append((start,len(text)))
        spans = [(a,b) for a,b in spans if a < b]
        active[document] = in_references
        if spans:
            ranges[(document,page)] = spans
    return ranges


class LocalE5:
    """Load a trusted, explicitly downloaded E5 directory; no model download here."""

    def __init__(self, path):
        path = Path(path).resolve()
        if not path.is_dir() or not (path / "modules.json").is_file():
            raise ValueError("Provide a local Sentence Transformers E5 model directory")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError("Install the optional semantic extra first") from exc
        fingerprint = hashlib.sha256()
        for file in sorted(path.rglob("*")):
            if file.is_file() and ".git" not in file.relative_to(path).parts and ".cache" not in file.relative_to(path).parts:
                with file.open("rb") as handle:
                    file_hash = hashlib.file_digest(handle, "sha256").hexdigest()
                fingerprint.update(json.dumps([file.relative_to(path).as_posix(), file_hash]).encode())
        versions = [importlib.metadata.version(p) for p in ("sentence-transformers", "transformers", "torch")]
        fingerprint.update(json.dumps(["e5-prefix-page-v1", versions]).encode())
        self.key = "e5:" + fingerprint.hexdigest()
        self.model = SentenceTransformer(str(path), device="cpu", local_files_only=True, trust_remote_code=False,
                                         model_kwargs={"use_safetensors": True}, default_prompt_name=None)
        self.dimension = self.model.get_sentence_embedding_dimension()
        if not isinstance(self.dimension, int) or not 1 <= self.dimension <= 4096:
            raise ValueError("Unsupported embedding dimension")
        self.max_tokens = min(512, self.model.max_seq_length)
        self.model.max_seq_length = self.max_tokens

    def fits(self, text, kind="passage"):
        ids = self.model.tokenizer(kind + ": " + text, add_special_tokens=True, truncation=False)["input_ids"]
        return len(ids) <= self.max_tokens

    def encode(self, texts, kind):
        if not all(self.fits(text, kind) for text in texts):
            raise ValueError("Text exceeds the model token limit")
        return self.model.encode([kind + ": " + text for text in texts], prompt="", batch_size=16,
                                 normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)


class SemanticIndex:
    def __init__(self, library, encoder):
        self.library = library
        self.encoder = encoder
        self.key = encoder.key
        self.dimension = encoder.dimension
        if not 1 <= self.dimension <= 4096:
            raise ValueError("Unsupported embedding dimension")
        self.format = f"<{self.dimension}f"

    def coverage(self, document_ids=None):
        scope, args = self.library.search_scope(document_ids, 'p.document_id')
        with self.library.connect() as db:
            total, indexed = db.execute("""SELECT count(*), count(s.page_id) FROM pages p
                LEFT JOIN semantic_pages s ON s.page_id=p.id AND s.model_key=? WHERE 1=1 """ + scope, (self.key, *args)).fetchone()
        return {"model_key": self.key, "indexed_pages": indexed, "total_pages": total}

    def index(self, limit=None):
        if limit is not None and not 1 <= limit <= 100000:
            raise ValueError("Limit must be between 1 and 100000 pages")
        with self.library.connect() as db:
            ids = [r[0] for r in db.execute("""SELECT p.id FROM pages p LEFT JOIN semantic_pages s
                ON s.page_id=p.id AND s.model_key=? WHERE s.page_id IS NULL ORDER BY p.id LIMIT ?""",
                (self.key, -1 if limit is None else limit))]
        for page_id in ids:
            with self.library.connect() as db:
                row = db.execute("SELECT id, document_id, page_number, text FROM pages WHERE id=?", (page_id,)).fetchone()
            if row is None:
                continue
            try:
                text = row["text"]
                spans = list(passages(text, self.encoder.fits))
                vectors = []
                for i in range(0, len(spans), 16):
                    batch = spans[i:i+16]
                    encoded = list(self.encoder.encode([text[a:b] for a, b in batch], "passage"))
                    if len(encoded) != len(batch):
                        raise ValueError("Wrong number of embeddings")
                    vectors.extend((self.key, page_id, a, b, struct.pack(self.format, *_unit(v, self.dimension)))
                                   for (a, b), v in zip(batch, encoded))
                with self.library.connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    current = db.execute("SELECT text FROM pages WHERE id=?", (page_id,)).fetchone()
                    if current is None or current[0] != text:
                        raise ValueError("Page changed during indexing; retry")
                    inserted = db.execute("INSERT OR IGNORE INTO semantic_pages VALUES (?,?)", (self.key, page_id)).rowcount
                    if inserted:
                        db.executemany("INSERT INTO semantic_chunks VALUES (?,?,?,?,?)", vectors)
                yield {"document_id": row["document_id"], "page_number": row["page_number"],
                       "status": "indexed" if inserted else "already_indexed", "chunks": len(vectors)}
            except Exception as exc:
                yield {"document_id": row["document_id"], "page_number": row["page_number"], "status": "error", "error": str(exc)}

    def search(self, query, limit=20, hybrid=False, *, document_ids=None):
        if not query.strip() or not 1 <= limit <= 100:
            raise ValueError("Provide a query and a limit between 1 and 100")
        coverage = self.coverage(document_ids)
        if coverage["total_pages"] and not coverage["indexed_pages"]:
            raise ValueError("No index for this model; run index first or use textual search")
        encoded = list(self.encoder.encode([query], "query"))
        if len(encoded) != 1:
            raise ValueError("Wrong number of query embeddings")
        q = _unit(encoded[0], self.dimension)
        best = {}
        scope, args = self.library.search_scope(document_ids)
        with self.library.connect() as db:
            db.execute("BEGIN")
            for row in db.execute("""SELECT c.*, p.document_id, p.page_number, d.title
                FROM semantic_chunks c JOIN pages p ON p.id=c.page_id
                JOIN documents d ON d.id=p.document_id WHERE c.model_key=? """ + scope, (self.key, *args)):
                similarity = _dot(q, struct.unpack(self.format, row["vector"]))
                key = (row["document_id"], row["page_number"])
                if key not in best or (similarity, -row["start_char"]) > (best[key]["semantic_score"], -best[key]["start_char"]):
                    best[key] = {"document_id": key[0], "page_number": key[1], "title": row["title"],
                                 "semantic_score": similarity, "start_char": row["start_char"], "end_char": row["end_char"]}
            count = 100 if hybrid else limit
            ranked = heapq.nsmallest(count, best.values(), key=lambda r: (-r["semantic_score"], r["document_id"], r["page_number"]))
            titles = self.library.bibliographic_titles(db, (hit['document_id'] for hit in ranked))
            for hit in ranked:
                hit['title'] = titles.get(hit['document_id'], hit['title'])
                page = db.execute("SELECT text FROM pages WHERE document_id=? AND page_number=?", (hit["document_id"], hit["page_number"])).fetchone()[0]
                hit["passage"] = page[hit["start_char"]:hit["end_char"]]
                hit["pdf_path"] = str(self.library.pdf_path(hit["document_id"]))
        if hybrid:
            lexical = self.library.search(query, 100, document_ids=document_ids)
            combined = {}
            for label, rows in (("semantic", ranked), ("lexical", lexical)):
                for rank, hit in enumerate(rows, 1):
                    key = (hit["document_id"], hit["page_number"])
                    entry = combined.setdefault(key, {"rrf_score": 0.0})
                    entry.update(hit)
                    entry[label+"_rank"] = rank
                    entry["rrf_score"] += 1 / (60 + rank)
            ranked = sorted(combined.values(), key=lambda r: (-r["rrf_score"], r["document_id"], r["page_number"]))[:limit]
        return {"mode": "hybrid" if hybrid else "semantic", "coverage": coverage, "results": ranked}

    def passage_candidates(self, text, *, document_ids=None):
        """Keep three exact passages per document, before cross-document diversity.

        Long selections are encoded in bounded query segments, never silently
        truncated. This is retrieval by similarity, not scientific entailment.
        """
        from .projects import digest
        if not isinstance(text,str) or not text.strip() or len(text) > 4000:
            raise ValueError('Selecciona un pasaje de hasta 4.000 caracteres para buscar conexiones.')
        coverage = self.coverage(document_ids)
        if not coverage['indexed_pages']:
            return {'coverage':coverage,'query_segments':0,'results':[]}
        spans = list(passages(text,lambda part:self.encoder.fits(part,'query')))
        encoded = list(self.encoder.encode([text[a:b] for a,b in spans],'query'))
        if len(encoded) != len(spans):
            raise ValueError('El modelo no ha podido codificar la selección completa.')
        vectors = [_unit(v,self.dimension) for v in encoded]
        query = _unit([math.fsum(v[i] for v in vectors)/len(vectors) for i in range(self.dimension)],self.dimension)
        scope, args = self.library.search_scope(document_ids)
        heaps, metadata, hashes = {}, {}, {}
        excluded_references = 0
        with self.library.connect() as db:
            db.execute('BEGIN')
            reference_spans = reference_ranges(db.execute('''SELECT p.document_id,p.page_number,p.text,d.page_count
                FROM pages p JOIN documents d ON d.id=p.document_id WHERE 1=1 ''' + scope +
                ' ORDER BY p.document_id,p.page_number',args))
            for row in db.execute('''SELECT c.*,p.document_id,p.page_number,p.text,d.title,d.author_text,r.metadata_json,r.id AS bibliography_run_id
                FROM semantic_chunks c JOIN pages p ON p.id=c.page_id
                JOIN documents d ON d.id=p.document_id
                LEFT JOIN bibliography_current b ON b.document_id=d.id
                LEFT JOIN bibliography_runs r ON r.id=b.run_id
                WHERE c.model_key=? ''' + scope,(self.key,*args)):
                try:
                    vector = struct.unpack(self.format,row['vector'])
                except struct.error as exc:
                    raise ValueError('El índice no es compatible. Actualízalo en Configuración.') from exc
                if not all(math.isfinite(v) for v in vector):
                    raise ValueError('El índice contiene un vector no válido. Actualízalo en Configuración.')
                document = row['document_id']
                start, end = row['start_char'], row['end_char']
                if not 0 <= start < end <= len(row['text']):
                    raise ValueError('El índice contiene posiciones no válidas. Actualízalo en Configuración.')
                reference_chars = sum(max(0,min(end,b)-max(start,a)) for a,b in reference_spans.get((document,row['page_number']),[]))
                if reference_chars >= .8*(end-start):
                    excluded_references += 1
                    continue
                score = _dot(query,vector)
                heap = heaps.setdefault(document,[])
                order = (score,-row['page_number'],-start)
                if len(heap) >= 3 and order <= heap[0][:3]:
                    continue
                if document not in metadata:
                    meta = json.loads(row['metadata_json'] or '{}')
                    from .bibliography import normalize_doi
                    doi = normalize_doi(meta.get('doi',''))
                    metadata[document] = {'title':meta.get('title') or row['title'],
                        'authors':'; '.join(a['name'] for a in meta.get('authors',[])) if meta else row['author_text'],
                        'year':meta.get('year'),'publication_key':'doi:'+doi if doi else 'document:'+document,
                        'bibliography_run_id':row['bibliography_run_id']}
                if row['page_id'] not in hashes:
                    hashes[row['page_id']] = digest(row['text'])
                item = (*order,end,row['text'][start:end],hashes[row['page_id']])
                if len(heap) < 3:
                    heapq.heappush(heap,item)
                else:
                    heapq.heapreplace(heap,item)
        results = []
        for document,heap in heaps.items():
            for score,page,start,end,quote,sha in heap:
                results.append({'document_id':document,'page_number':-page,'start_char':-start,'end_char':end,
                                'quote':quote,'page_sha':sha,'semantic_score':score,**metadata[document]})
        results.sort(key=lambda hit:(-hit['semantic_score'],hit['document_id'],hit['page_number'],hit['start_char']))
        return {'coverage':coverage,'query_segments':len(spans),'excluded_reference_chunks':excluded_references,'results':results}

    def related(self, document_id, limit=20):
        """Centroid similarity, not a citation or evidence of agreement."""
        if self.library.get(document_id) is None or not 1 <= limit <= 100:
            raise ValueError("Unknown document or invalid limit")
        totals = {}
        with self.library.connect() as db:
            for row in db.execute("""SELECT p.document_id, d.title, c.vector FROM semantic_chunks c
                JOIN pages p ON p.id=c.page_id JOIN documents d ON d.id=p.document_id
                WHERE c.model_key=?""", (self.key,)):
                item = totals.setdefault(row["document_id"], [row["title"], [0.0]*self.dimension, 0])
                for i, v in enumerate(struct.unpack(self.format, row["vector"])):
                    item[1][i] += v
                item[2] += 1
            titles = self.library.bibliographic_titles(db, totals)
        if document_id not in totals:
            raise ValueError("No indexed passages for this document")
        source = _unit(totals[document_id][1], self.dimension)
        results = []
        for key, (title, vector, count) in totals.items():
            if key != document_id and math.hypot(*vector):
                results.append({"document_id": key, "title": titles.get(key, title), "semantic_score": _dot(source, _unit(vector, self.dimension)), "indexed_chunks": count})
        results.sort(key=lambda r: (-r["semantic_score"], r["document_id"]))
        return {"relation": "semantic_similarity_only", "coverage": self.coverage(), "results": results[:limit]}
