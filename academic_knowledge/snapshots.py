"""Consistent, query-only SQLite snapshots shared by read-only research views."""

import sqlite3
from contextlib import closing, contextmanager


class SnapshotLibrary:
    def __init__(self, db):
        self.db = db

    @contextmanager
    def connect(self):
        with self.db:
            yield self.db


@contextmanager
def read_snapshot(library):
    with closing(sqlite3.connect(':memory:')) as db:
        db.row_factory = sqlite3.Row
        with library.connect() as source:
            source.backup(db)
        db.execute('PRAGMA query_only=ON')
        yield SnapshotLibrary(db)
