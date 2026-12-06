"""Local command line interface; JSON output for future integrations."""

import argparse
import json
from pathlib import Path

from .batch import bibliography_status, enrich_pending
from .bibliography import Bibliography, MAX_TEI_BYTES
from .bibliometrics import CitationNetwork
from .evaluation import evaluate, load_questions
from .grobid import extract_local
from .ingest import discover, import_pdf
from .semantic import LocalE5, SemanticIndex
from .store import Library


def emit(value):
    print(json.dumps(value, ensure_ascii=False))


def emit_batch(items):
    failed = False
    for item in items:
        emit(item)
        failed |= item["status"] == "error"
    return int(failed)


def add_search_options(parser):
    parser.add_argument("--mode", choices=("text", "semantic", "hybrid"), default="text")
    parser.add_argument("--model", type=Path, help="Explicit local E5 directory")


def semantic_index(library, args):
    if args.model is None:
        raise ValueError("Provide --model /path/to/local/e5")
    return SemanticIndex(library, LocalE5(args.model))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local academic library (no external APIs)")
    parser.add_argument("--library", type=Path, default=Path("data"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    ingest = commands.add_parser("import")
    ingest.add_argument("paths", nargs="+")
    commands.add_parser("list")
    search = commands.add_parser("search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=20)
    add_search_options(search)
    page = commands.add_parser("page")
    page.add_argument("document_id")
    page.add_argument("number", type=int)
    enrich = commands.add_parser("enrich", help="Extract bibliography with local GROBID or supplied TEI")
    enrich.add_argument("document_id")
    enrich.add_argument("--tei", type=Path)
    enrich.add_argument("--port", type=int, default=8070)
    enrich.add_argument("--timeout", type=int, default=180)
    batch = commands.add_parser("enrich-pending")
    batch.add_argument("--port", type=int, default=8070)
    batch.add_argument("--timeout", type=int, default=180)
    batch.add_argument("--limit", type=int)
    commands.add_parser("bibliography-status")
    refs = commands.add_parser("references")
    refs.add_argument("document_id")
    refs.add_argument("--run", type=int)
    history = commands.add_parser("history")
    history.add_argument("document_id")
    commands.add_parser("links")
    review = commands.add_parser("review-reference")
    review.add_argument("document_id")
    review.add_argument("ref_id")
    review.add_argument("decision", choices=("accept", "reject", "reset"))
    review.add_argument("--target")
    review.add_argument("--note", required=True)
    review_history = commands.add_parser("review-history")
    review_history.add_argument("document_id")
    graph = commands.add_parser("graph")
    graph.add_argument("--include-doi", action="store_true", help="Include unreviewed unique DOI matches")
    index = commands.add_parser("index")
    index.add_argument("--model", type=Path, required=True)
    index.add_argument("--limit", type=int, help="Maximum pending pages to attempt")
    status = commands.add_parser("index-status")
    status.add_argument("--model", type=Path, required=True)
    related = commands.add_parser("related")
    related.add_argument("document_id")
    related.add_argument("--model", type=Path, required=True)
    related.add_argument("--limit", type=int, default=20)
    benchmark = commands.add_parser("evaluate")
    benchmark.add_argument("questions", type=Path)
    benchmark.add_argument("--k", type=int, default=10)
    add_search_options(benchmark)
    web = commands.add_parser("web", help="Start the private local browser interface")
    web.add_argument("--port", type=int, default=8765)
    web.add_argument("--model", type=Path, help="Optional local E5 directory")
    profile = commands.add_parser("knowledge-import-profile", help="Import a versioned domain vocabulary")
    profile.add_argument("path", type=Path)
    profile.add_argument("--language", default="es")
    commands.add_parser("knowledge-export")
    evidence = commands.add_parser("knowledge-evidence", help="Attach or detach supplementary evidence")
    evidence.add_argument("assertion", type=int)
    evidence.add_argument("evidence", type=int)
    evidence.add_argument("operation", choices=("attach","detach"))
    evidence.add_argument("--note", required=True)
    proposals = commands.add_parser("knowledge-propose", help="Export unreviewed local model proposals from selected evidence")
    proposals.add_argument("term", type=int)
    proposals.add_argument("evidence", type=int, nargs="+")
    proposals.add_argument("--model", required=True)
    proposals.add_argument("--offline-confirmed", action="store_true", help="Confirm the trusted Ollama server is local-only and offline")
    proposals.add_argument("--port", type=int, default=11434)
    proposals.add_argument("--timeout", type=int, default=180)
    analytics = commands.add_parser("knowledge-analyze", help="Analyze curated knowledge in the local corpus")
    analytics.add_argument("--project", type=int)
    analytics.add_argument("--domain")
    analytics.add_argument("--include-candidates", action="store_true")
    compare = commands.add_parser("knowledge-compare")
    compare.add_argument("left", type=int)
    compare.add_argument("right", type=int)
    compare.add_argument("--project", type=int)
    compare.add_argument("--include-candidates", action="store_true")
    mentions = commands.add_parser("knowledge-mentions", help="Find literal label or alias candidates")
    mentions.add_argument("term", type=int)
    mentions.add_argument("--project", type=int)
    mentions.add_argument("--after", type=int, default=0)
    mentions.add_argument("--page-limit", type=int, default=250)
    mentions.add_argument("--hit-limit", type=int, default=100)
    args = parser.parse_args(argv)
    try:
        library = Library(args.library)
        if args.command == "init":
            emit({"library": str(library.root), "schema": 7})
        elif args.command == "import":
            failed = False
            for source in discover(args.paths):
                try:
                    emit({"source": str(source), **import_pdf(library, source)})
                except Exception as exc:
                    failed = True
                    emit({"source": str(source), "status": "error", "error": str(exc)})
            return int(failed)
        elif args.command == "list":
            emit(library.documents())
        elif args.command == "search":
            if args.mode == "text":
                emit(library.search(args.query, args.limit))
            else:
                emit(semantic_index(library, args).search(args.query, args.limit, args.mode == "hybrid"))
        elif args.command == "page":
            result = library.page(args.document_id, args.number)
            if result is None:
                emit({"error": "Page not found"})
                return 1
            emit(result)
        elif args.command == "enrich":
            if args.tei is not None:
                with args.tei.open("rb") as handle:
                    data = handle.read(MAX_TEI_BYTES + 1)
                source = "supplied_tei"
            else:
                data = extract_local(library, args.document_id, args.port, args.timeout)
                source = "local_grobid"
            emit(Bibliography(library).ingest(args.document_id, data, source))
        elif args.command == "enrich-pending":
            return emit_batch(enrich_pending(library, args.port, args.timeout, args.limit))
        elif args.command == "bibliography-status":
            emit(bibliography_status(library))
        elif args.command == "references":
            result = Bibliography(library).read(args.document_id, args.run)
            if result is None:
                emit({"error": "No bibliography extraction for this document"})
                return 1
            emit(result)
        elif args.command == "history":
            emit(Bibliography(library).history(args.document_id))
        elif args.command == "links":
            emit(CitationNetwork(library).links())
        elif args.command == "review-reference":
            emit(CitationNetwork(library).review(args.document_id, args.ref_id, args.decision, args.note, args.target))
        elif args.command == "review-history":
            emit(CitationNetwork(library).history(args.document_id))
        elif args.command == "graph":
            emit(CitationNetwork(library).graph(args.include_doi))
        elif args.command == "index":
            return emit_batch(semantic_index(library, args).index(args.limit))
        elif args.command == "index-status":
            emit(semantic_index(library, args).coverage())
        elif args.command == "related":
            emit(semantic_index(library, args).related(args.document_id, args.limit))
        elif args.command == "knowledge-import-profile":
            from .knowledge import Knowledge
            with args.path.open("rb") as handle:
                raw = handle.read(1024*1024+1)
            if len(raw) > 1024*1024:
                raise ValueError("Profile exceeds 1 MiB")
            emit(Knowledge(library).import_profile(json.loads(raw),args.language))
        elif args.command == "knowledge-export":
            from .knowledge import Knowledge
            emit(Knowledge(library).snapshot())
        elif args.command == "knowledge-evidence":
            from .knowledge import Knowledge
            event = Knowledge(library).change_evidence(args.assertion,args.evidence,args.operation,args.note)
            emit({"event_id":event,"status":"review_required"})
        elif args.command == "knowledge-propose":
            from .proposals import LocalOllama, propose
            engine = LocalOllama(args.model,offline_confirmed=args.offline_confirmed,port=args.port,timeout=args.timeout)
            emit(propose(library,args.term,args.evidence,engine))
        elif args.command in ("knowledge-analyze", "knowledge-compare", "knowledge-mentions"):
            from .analytics import KnowledgeAnalytics
            analytics = KnowledgeAnalytics(library)
            if args.command == "knowledge-analyze":
                emit(analytics.summary(args.project, args.domain, args.include_candidates))
            elif args.command == "knowledge-compare":
                emit(analytics.compare(args.left, args.right, args.project, args.include_candidates))
            else:
                emit(analytics.mentions(args.term, args.project, args.after, args.page_limit, args.hit_limit))
        elif args.command == "web":
            from .web import serve
            index = semantic_index(library, args) if args.model is not None else None
            serve(library, Bibliography(library), CitationNetwork(library), import_pdf, args.port, index)
        elif args.command == "evaluate":
            if args.mode == "text":
                report = evaluate(library, load_questions(args.questions), library.search, args.k)
            else:
                index = semantic_index(library, args)
                report = evaluate(library, load_questions(args.questions),
                                  lambda query, limit: index.search(query, limit, args.mode == "hybrid")["results"], args.k)
                report["coverage"] = index.coverage()
            emit({"mode": args.mode, **report})
    except (OSError, ValueError, RuntimeError) as exc:
        emit({"error": str(exc)})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
