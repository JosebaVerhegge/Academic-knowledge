"""Evidence-grounded, domain-neutral knowledge layer. No automatic scientific claims."""

import hashlib
import json
import re
import unicodedata

from .projects import clean, digest, Projects
from .support import SCHEMA as SUPPORT_SCHEMA, current_supports

KINDS = {"definition", "argument", "hypothesis", "result", "critique", "method"}
TERM_PREDICATES = {"related_to", "broader_than", "distinct_from", "applies_to"}
ARGUMENT_PREDICATES = {"supports", "questions", "contradicts", "extends"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS knowledge_domains (
    id TEXT PRIMARY KEY, label TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge_profiles (
    domain_id TEXT NOT NULL REFERENCES knowledge_domains(id),
    version INTEGER NOT NULL, sha TEXT NOT NULL, content TEXT NOT NULL,
    PRIMARY KEY(domain_id,version)
);
CREATE TABLE IF NOT EXISTS knowledge_terms (
    id INTEGER PRIMARY KEY, domain_id TEXT NOT NULL REFERENCES knowledge_domains(id),
    kind TEXT NOT NULL, language TEXT NOT NULL, label TEXT NOT NULL,
    label_key TEXT NOT NULL, scope TEXT NOT NULL, scope_key TEXT NOT NULL,
    UNIQUE(domain_id,kind,language,label_key,scope_key)
);
CREATE TABLE IF NOT EXISTS knowledge_aliases (
    term_id INTEGER NOT NULL REFERENCES knowledge_terms(id),
    language TEXT NOT NULL, label TEXT NOT NULL, label_key TEXT NOT NULL,
    PRIMARY KEY(term_id,language,label_key)
);
CREATE TABLE IF NOT EXISTS knowledge_assertions (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN ('definition','argument','hypothesis','result','critique','method','term_relation','argument_relation')),
    term_id INTEGER REFERENCES knowledge_terms(id),
    object_term_id INTEGER REFERENCES knowledge_terms(id),
    left_id INTEGER REFERENCES knowledge_assertions(id),
    right_id INTEGER REFERENCES knowledge_assertions(id),
    predicate TEXT NOT NULL, body TEXT NOT NULL, attribution TEXT NOT NULL,
    evidence_id INTEGER NOT NULL REFERENCES research_evidence(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (kind='term_relation' AND term_id IS NOT NULL AND object_term_id IS NOT NULL
         AND term_id<>object_term_id AND left_id IS NULL AND right_id IS NULL AND predicate<>'') OR
        (kind='argument_relation' AND term_id IS NULL AND object_term_id IS NULL
         AND left_id IS NOT NULL AND right_id IS NOT NULL AND left_id<>right_id AND predicate<>'') OR
        (kind NOT IN ('term_relation','argument_relation') AND term_id IS NOT NULL
         AND object_term_id IS NULL AND left_id IS NULL AND right_id IS NULL AND predicate='')
    )
);
CREATE TABLE IF NOT EXISTS knowledge_reviews (
    id INTEGER PRIMARY KEY, assertion_id INTEGER NOT NULL REFERENCES knowledge_assertions(id),
    decision TEXT NOT NULL CHECK(decision IN ('accept','reject','reset')),
    note TEXT NOT NULL CHECK(length(trim(note))>0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS knowledge_review_assertion ON knowledge_reviews(assertion_id,id);
CREATE INDEX IF NOT EXISTS knowledge_assertion_term ON knowledge_assertions(term_id);
CREATE INDEX IF NOT EXISTS knowledge_assertion_evidence ON knowledge_assertions(evidence_id);
""" + SUPPORT_SCHEMA


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", value):
        raise ValueError("Invalid domain or category identifier")
    return value


def language(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8}){0,3}", value.lower()):
        raise ValueError("Provide a language code, e.g. es, en, pt")
    return value.lower()


def source_current(row):
    text = row["current_text"]
    return (digest(text) == row["page_sha"] and
            text[row["start_char"]:row["end_char"]] == row["quote"])


class Knowledge:
    def __init__(self, library):
        self.library = library

    def add_domain(self, domain, label):
        domain, label = identifier(domain), clean(label, 200)
        with self.library.connect() as db:
            db.execute("INSERT OR IGNORE INTO knowledge_domains VALUES (?,?)", (domain, label))
            if db.execute("SELECT label FROM knowledge_domains WHERE id=?", (domain,)).fetchone()[0] != label:
                raise ValueError("Domain exists with a different label")
        return domain

    @staticmethod
    def _term(db, domain, kind, lang, label, scope):
        key = (identifier(domain), identifier(kind), language(lang))
        label, scope = clean(label, 200), clean(scope, 500, False)
        if db.execute("SELECT 1 FROM knowledge_domains WHERE id=?", (domain,)).fetchone() is None:
            raise ValueError("Unknown domain")
        db.execute("""INSERT OR IGNORE INTO knowledge_terms(domain_id,kind,language,label,label_key,scope,scope_key)
            VALUES (?,?,?,?,?,?,?)""", (*key, label, normalized(label), scope, normalized(scope)))
        return db.execute("""SELECT id FROM knowledge_terms WHERE domain_id=? AND kind=? AND language=?
            AND label_key=? AND scope_key=?""", (*key, normalized(label), normalized(scope))).fetchone()[0]

    def add_term(self, domain, kind, lang, label, scope=""):
        with self.library.connect() as db:
            return self._term(db, domain, kind, lang, label, scope)

    def add_alias(self, term, lang, label):
        lang, label = language(lang), clean(label, 200)
        with self.library.connect() as db:
            self._require(db, "knowledge_terms", term)
            db.execute("INSERT OR IGNORE INTO knowledge_aliases VALUES (?,?,?,?)", (term, lang, label, normalized(label)))

    def import_profile(self, profile, lang="es"):
        # Seed labels are vocabulary, not extracted or reviewed scientific facts.
        lang = language(lang)
        if not isinstance(profile, dict) or type(profile.get("version")) is not int or profile["version"] < 1:
            raise ValueError("Profile must have a positive integer version")
        domain = identifier(profile.get("id"))
        labels, dimensions = profile.get("labels"), profile.get("dimensions")
        if not isinstance(labels, dict) or lang not in labels or not isinstance(dimensions, list):
            raise ValueError("Profile is missing labels or dimensions")
        label = clean(labels[lang], 200)
        seed_lang = language(profile.get("seed_language", "es"))
        entries = []
        for dim in dimensions:
            if not isinstance(dim, dict) or not isinstance(dim.get("seeds"), list):
                raise ValueError("Invalid profile dimension")
            kind = identifier(dim.get("id"))
            entries.extend((kind, clean(seed, 200)) for seed in dim["seeds"])
        content = json.dumps(profile, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        sha = hashlib.sha256(content.encode()).hexdigest()
        with self.library.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO knowledge_domains VALUES (?,?)", (domain, label))
            previous = db.execute("SELECT sha FROM knowledge_profiles WHERE domain_id=? AND version=?",
                                  (domain,profile["version"])).fetchone()
            if previous and previous[0] != sha:
                raise ValueError("Profile content changed without a new version")
            db.execute("INSERT OR IGNORE INTO knowledge_profiles VALUES (?,?,?,?)", (domain,profile["version"],sha,content))
            ids = [self._term(db,domain,kind,seed_lang,seed,"") for kind,seed in entries]
        return {"domain":domain,"version":profile["version"],"sha":sha,"term_ids":sorted(set(ids)),"status":"vocabulary_only"}

    @staticmethod
    def _require(db, table, key):
        # Table is internal only; callers pass fixed literals.
        row = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone()
        if row is None:
            raise ValueError("Unknown knowledge record")
        return dict(row)

    @staticmethod
    def _evidence(db, evidence):
        row = db.execute("""SELECT e.*,p.text AS current_text FROM research_evidence e
            JOIN pages p ON p.document_id=e.document_id AND p.page_number=e.page_number WHERE e.id=?""",
            (evidence,)).fetchone()
        if row is None:
            raise ValueError("Unknown source evidence")
        if Projects._require(db, row['project_id'])['archived']:
            raise ValueError('Restaura el proyecto para modificar sus afirmaciones.')
        if not source_current(row):
            raise ValueError("Source evidence is stale; capture a new fragment")
        return dict(row)

    def add_statement(self, term, kind, body, evidence, attribution=""):
        if kind not in KINDS:
            raise ValueError("Invalid statement kind")
        return self._insert(kind,body,evidence,attribution,term=term)

    def add_term_relation(self, term, predicate, other, body, evidence):
        if predicate not in TERM_PREDICATES or term == other:
            raise ValueError("Invalid term relation")
        return self._insert("term_relation",body,evidence,"",term=term,other=other,predicate=predicate)

    def add_argument_relation(self, left, predicate, right, body, evidence):
        if predicate not in ARGUMENT_PREDICATES or left == right:
            raise ValueError("Invalid argument relation")
        return self._insert("argument_relation",body,evidence,"",left=left,right=right,predicate=predicate)

    def _insert(self, kind, body, evidence, attribution, *, term=None, other=None, left=None, right=None, predicate=""):
        body, attribution = clean(body,12000), clean(attribution,500,False)
        with self.library.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            source = self._evidence(db,evidence)
            for key in (term,other):
                if key is not None:
                    self._require(db,"knowledge_terms",key)
            for key in (left,right):
                if key is not None:
                    endpoint = self._require(db,"knowledge_assertions",key)
                    if endpoint["kind"] not in KINDS:
                        raise ValueError("Argument relations require two statements")
                    if self._evidence(db,endpoint["evidence_id"])["project_id"] != source["project_id"]:
                        raise ValueError("Argument relation endpoints must belong to the same research project")
            return db.execute("""INSERT INTO knowledge_assertions(kind,term_id,object_term_id,left_id,right_id,predicate,body,attribution,evidence_id)
                VALUES (?,?,?,?,?,?,?,?,?)""",(kind,term,other,left,right,predicate,body,attribution,evidence)).lastrowid

    def change_evidence(self, assertion, evidence, action, note):
        """Edit support by event; a changed evidence set requires a new review."""
        if action not in ('attach','detach'):
            raise ValueError('Invalid evidence action')
        note = clean(note,4000)
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            record = self._require(db,'knowledge_assertions',assertion)
            if record['evidence_id']==evidence:
                raise ValueError('Primary evidence is immutable')
            primary = self._require(db,'research_evidence',record['evidence_id'])
            if Projects._require(db, primary['project_id'])['archived']:
                raise ValueError('Restaura el proyecto para modificar sus afirmaciones.')
            source = self._require(db,'research_evidence',evidence)
            if source['project_id']!=primary['project_id']:
                raise ValueError('Supplementary evidence must belong to the same project')
            last = db.execute('''SELECT action FROM knowledge_evidence_events
                WHERE assertion_id=? AND evidence_id=? ORDER BY id DESC LIMIT 1''', (assertion,evidence)).fetchone()
            active = last is not None and last[0]=='attach'
            if (action=='attach')==active:
                raise ValueError('Evidence is already in the requested state')
            if action=='attach':
                self._evidence(db,record['evidence_id'])
                self._evidence(db,evidence)
            event = db.execute('INSERT INTO knowledge_evidence_events(assertion_id,evidence_id,action,note) VALUES (?,?,?,?)',
                (assertion,evidence,action,note)).lastrowid
            db.execute('INSERT INTO knowledge_reviews(assertion_id,decision,note) VALUES (?,?,?)',
                (assertion,'reset',f'Evidence set changed (event {event}); review required'))
            return event

    @staticmethod
    def _assertions(db):
        rows = [dict(r) for r in db.execute("""SELECT a.*,e.project_id,e.document_id,e.page_number,e.quote,
            e.page_sha,e.start_char,e.end_char,p.text AS current_text,d.title AS document_title,
            v.id AS review_id,v.decision AS decision,v.note AS review_note
            FROM knowledge_assertions a JOIN research_evidence e ON e.id=a.evidence_id
            JOIN pages p ON p.document_id=e.document_id AND p.page_number=e.page_number
            JOIN documents d ON d.id=e.document_id
            LEFT JOIN knowledge_reviews v ON v.id=(SELECT max(id) FROM knowledge_reviews WHERE assertion_id=a.id)
            ORDER BY a.id""")]
        supports = current_supports(db)
        by_id = {}
        for r in rows:
            primary_current = source_current(r)
            r.pop("current_text")
            r["primary_source_status"] = "exact_in_extracted_text" if primary_current else "stale_extraction"
            r["supporting_evidence"] = supports.get(r["id"],[])
            current = primary_current and all(s["source_status"]=="exact_in_extracted_text" for s in r["supporting_evidence"])
            r["source_status"] = "exact_in_extracted_text" if current else "stale_extraction"
            r["status"] = ("rejected" if r["decision"]=="reject" else "stale_source" if not current else
                           "reviewed" if r["decision"]=="accept" else "candidate")
            by_id[r["id"]] = r
        for r in rows:
            if r["kind"]=="argument_relation" and r["status"]=="reviewed":
                if any(by_id[key]["status"]!="reviewed" or by_id[key]["review_id"]>r["review_id"]
                       for key in (r["left_id"],r["right_id"])):
                    r["status"] = "stale_dependency"
        return rows

    def review(self, assertion, decision, note):
        if decision not in ("accept","reject","reset"):
            raise ValueError("Invalid review decision")
        note = clean(note,4000)
        with self.library.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = {r["id"]:r for r in self._assertions(db)}
            if assertion not in rows:
                raise ValueError("Unknown assertion")
            row = rows[assertion]
            if Projects._require(db, row['project_id'])['archived']:
                raise ValueError('Restaura el proyecto para modificar sus afirmaciones.')
            if decision=="accept":
                if row["source_status"]!="exact_in_extracted_text":
                    raise ValueError("Cannot accept stale evidence")
                if row["kind"]=="argument_relation" and any(rows[k]["status"]!="reviewed" for k in (row["left_id"],row["right_id"])):
                    raise ValueError("Review both argument endpoints first")
            return db.execute("INSERT INTO knowledge_reviews(assertion_id,decision,note) VALUES (?,?,?)",
                              (assertion,decision,note)).lastrowid

    def snapshot(self, project=None, query=""):
        query = normalized(clean(query,200,False))
        with self.library.connect() as db:
            db.execute("BEGIN")
            if project is not None and db.execute("SELECT 1 FROM projects WHERE id=?", (project,)).fetchone() is None:
                raise ValueError("Unknown research project")
            domains = [dict(r) for r in db.execute("SELECT * FROM knowledge_domains ORDER BY id")]
            terms = [dict(r) for r in db.execute("SELECT id,domain_id,kind,language,label,scope FROM knowledge_terms ORDER BY label_key,id")]
            aliases = {}
            for r in db.execute("SELECT term_id,language,label FROM knowledge_aliases ORDER BY language,label_key"):
                aliases.setdefault(r["term_id"],[]).append({"language":r["language"],"label":r["label"]})
            for t in terms:
                t["aliases"] = aliases.get(t["id"],[])
            assertions = self._assertions(db)
            history = [dict(r) for r in db.execute("SELECT * FROM knowledge_reviews ORDER BY id")]
            support_history = [dict(r) for r in db.execute("SELECT * FROM knowledge_evidence_events ORDER BY id")]
            profiles = [dict(r) for r in db.execute("SELECT domain_id,version,sha FROM knowledge_profiles ORDER BY domain_id,version")]
        if project is not None:
            assertions = [r for r in assertions if r["project_id"]==project]
        if query:
            selected = {t["id"] for t in terms if query in normalized(t["label"]) or
                        any(query in normalized(a["label"]) for a in t["aliases"])}
            terms = [t for t in terms if t["id"] in selected]
            # Relations between assertions are included if both endpoints match.
            retained = {r["id"] for r in assertions if r["term_id"] in selected or r["object_term_id"] in selected}
            assertions = [r for r in assertions if r["id"] in retained or
                          (r["kind"]=="argument_relation" and r["left_id"] in retained and r["right_id"] in retained)]
        included = {r["id"] for r in assertions}
        return {"domains":domains,"profiles":profiles,"terms":terms,"assertions":assertions,
                "review_history":[r for r in history if r["assertion_id"] in included],
                "evidence_history":[r for r in support_history if r["assertion_id"] in included],
                "scope_note":"Researcher-authored statements and judgments; reviewed means human acceptance, not scientific truth. Exact quotes refer to extracted text, not a visual PDF check."}
