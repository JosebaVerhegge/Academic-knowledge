"""Local command line interface; JSON output for future integrations."""

import argparse
import json
from pathlib import Path

from .bibliography import Bibliography, MAX_TEI_BYTES
from .grobid import extract_local
from .ingest import discover, import_pdf
from .store import Library


def emit(value):
    print(json.dumps(value, ensure_ascii=False))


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
    page = commands.add_parser("page")
    page.add_argument("document_id")
    page.add_argument("number", type=int)
    enrich = commands.add_parser("enrich", help="Extract bibliography with local GROBID or supplied TEI")
    enrich.add_argument("document_id")
    enrich.add_argument("--tei", type=Path)
    enrich.add_argument("--port", type=int, default=8070)
    enrich.add_argument("--timeout", type=int, default=180)
    refs = commands.add_parser("references")
    refs.add_argument("document_id")
    refs.add_argument("--run", type=int)
    history = commands.add_parser("history")
    history.add_argument("document_id")
    commands.add_parser("links")
    args = parser.parse_args(argv)
    try:
        library = Library(args.library)
        if args.command == "init":
            emit({"library": str(library.root), "schema": 2})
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
            emit(library.search(args.query, args.limit))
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
        elif args.command == "references":
            result = Bibliography(library).read(args.document_id, args.run)
            if result is None:
                emit({"error": "No bibliography extraction for this document"})
                return 1
            emit(result)
        elif args.command == "history":
            emit(Bibliography(library).history(args.document_id))
        elif args.command == "links":
            emit(Bibliography(library).links())
    except (OSError, ValueError, RuntimeError) as exc:
        emit({"error": str(exc)})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
