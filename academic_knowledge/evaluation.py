"""Reproducible retrieval evaluation against researcher-labelled PDF pages."""

import json
from pathlib import Path


def load_questions(path):
    with Path(path).open("rb") as handle:
        raw = handle.read(2*1024*1024 + 1)
    if len(raw) > 2*1024*1024:
        raise ValueError("Evaluation file exceeds 2 MiB")
    return json.loads(raw)


def evaluate(library, questions, retriever, k=10):
    if not 1 <= k <= 100 or not isinstance(questions, list) or not 1 <= len(questions) <= 1000:
        raise ValueError("Expected 1–1000 labelled queries and k between 1 and 100")
    labelled = []
    for item in questions:
        if not isinstance(item, dict) or not isinstance(item.get("query"), str) or not item["query"].strip():
            raise ValueError("Every question requires non-empty query text")
        pages = item.get("relevant_pages")
        if not isinstance(pages, list) or not pages:
            raise ValueError("Every query requires at least one labelled relevant page")
        relevant = set()
        for page in pages:
            if not isinstance(page, dict) or not isinstance(page.get("document_id"), str) or type(page.get("page_number")) is not int:
                raise ValueError("Each relevant page needs document_id and integer page_number")
            key = page["document_id"], page["page_number"]
            if library.page(*key) is None:
                raise ValueError(f"Unknown labelled page: {key}")
            relevant.add(key)
        labelled.append((item["query"], relevant))
    rows = []
    for query, relevant in labelled:
        hits = retriever(query, k)
        keys = list(dict.fromkeys((r["document_id"], r["page_number"]) for r in hits))[:k]
        positions = [i for i, key in enumerate(keys, 1) if key in relevant]
        rows.append({"query": query, "labelled_relevant_pages": len(relevant), "retrieved_relevant_pages": len(positions),
                     "hit": bool(positions), "reciprocal_rank": 1/positions[0] if positions else 0.0,
                     "labelled_recall": len(positions)/len(relevant)})
    n = len(rows)
    return {"k": k, "queries": n, "hit_rate": sum(r["hit"] for r in rows)/n,
            "mean_reciprocal_rank": sum(r["reciprocal_rank"] for r in rows)/n,
            "mean_labelled_recall": sum(r["labelled_recall"] for r in rows)/n,
            "per_query": rows, "note": "Recall is limited to the manually labelled pages; not corpus-wide recall."}
