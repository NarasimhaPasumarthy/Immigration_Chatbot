import json
import sqlite3
from pathlib import Path

from sources import fetch_fr, fetch_uscis_news

# reg_monitor\data\monitor.db, wherever you run the script from
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "monitor.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    document_number  TEXT PRIMARY KEY,
    source           TEXT NOT NULL,
    title            TEXT,
    doc_type         TEXT,
    publication_date TEXT,
    html_url         TEXT,
    abstract         TEXT,
    raw_json         TEXT,
    status           TEXT DEFAULT 'new',
    fetched_at       TEXT DEFAULT CURRENT_TIMESTAMP
)
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(SCHEMA)
    return conn


def save_docs(conn, docs, source):
    """Insert docs; skip any document_number already in the table. Returns # new."""
    before = conn.total_changes
    conn.executemany(
        """INSERT OR IGNORE INTO documents
           (document_number, source, title, doc_type, publication_date,
            html_url, abstract, raw_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (d["document_number"], source, d["title"], d["type"],
             d["publication_date"], d["html_url"], d.get("abstract"), json.dumps(d))
            for d in docs
        ],
    )
    conn.commit()
    return conn.total_changes - before


if __name__ == "__main__":
    conn = connect()
    sources = [
        ("federal_register", fetch_fr.fetch_all),
        ("uscis_news", fetch_uscis_news.fetch_all),
    ]
    for name, fetcher in sources:
        docs = fetcher()
        new = save_docs(conn, docs, name)
        print(f"{name}: fetched {len(docs)} | new {new}")
    total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    print("Total in DB:", total)
    conn.close()
