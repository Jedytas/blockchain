import hashlib
import sqlite3
from contextlib import closing


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).digest()


class Reports:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS reports (
                    sample_id INTEGER NOT NULL,
                    digest TEXT NOT NULL,
                    body TEXT NOT NULL,
                    PRIMARY KEY (sample_id, digest)
                )
            """)

    def save(self, registry, number, text, actor):
        digest = fingerprint(text)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO reports VALUES (?, ?, ?)",
                       (number, digest.hex(), text))
            # При отказе контракта SQLite откатит вставку.
            registry.send(registry.functions.addResearchResult(number, digest), actor)

    def verify(self, number, history, show_text):
        with closing(sqlite3.connect(self.path)) as db:
            for event in history:
                if not event["hash"]:
                    continue
                row = db.execute(
                    "SELECT body FROM reports WHERE sample_id = ? AND digest = ?",
                    (number, event["hash"])
                ).fetchone()
                if not row:
                    event["check"] = "missing"
                elif fingerprint(row[0]).hex() != event["hash"]:
                    event["check"] = "changed"
                else:
                    event["check"] = "ok"
                    if show_text:
                        event["text"] = row[0]
