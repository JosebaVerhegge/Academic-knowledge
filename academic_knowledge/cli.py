"""Local command line interface; JSON output for future integrations."""

import argparse
import json
from pathlib import Path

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
    args = parser.parse_args(argv)
    try:
        library = Library(args.library)
        if args.command == "init":
            emit({"library": str(library.root), "schema": 1})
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
    except (OSError, ValueError, RuntimeError) as exc:
        emit({"error": str(exc)})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
