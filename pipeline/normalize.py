import html
import sqlite3

from pipeline.store import connect

def normalize_all(conn):
    """Fill documents.clean_text for every row that doesn't have it yet. Returns # done."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(documents)")]
    if "clean_text" not in cols:  # first run only: add the new column
        conn.execute("ALTER TABLE documents ADD COLUMN clean_text TEXT")

    rows = conn.execute(
        "SELECT document_number, source, title, abstract FROM documents WHERE clean_text IS NULL").fetchall()
    for num, source, title, abstract in rows:
        body = diff_to_text(abstract) if source == "page_watch" else abstract
        conn.execute("UPDATE documents SET clean_text = ? WHERE document_number = ?",
                     (clean(f"{title}\n\n{body or ''}"), num))
    conn.commit()
    return len(rows)

def clean(text):
    """Turn HTML codes like &nbsp; &amp; back into real characters."""
    text = html.unescape(text or "")   # "or ''" handles rows where abstract is empty (None)
    return text.replace("\xa0", " ").strip()

def diff_to_text(diff):
    """Keep only removed/added lines from a diff, labelled in plain English."""
    out = []
    for line in (diff or "").splitlines():
        if line in ("--- before", "+++ after"):   # the 2 header lines detect.py writes
            continue
        if line.startswith("-"):
            out.append("REMOVED: " + line[1:])     # [1:] drops the "-" symbol
        elif line.startswith("+"):
            out.append("ADDED: " + line[1:])
    return "\n".join(out)


if __name__ == "__main__":
    # self-checks: silent if OK, AssertionError if clean()/diff_to_text() break
    assert clean("the&nbsp;rule &amp; law") == "the rule & law"
    assert clean(" hello ") == "hello"
    assert clean(None) == ""
    assert diff_to_text("--- before\n+++ after\n@@ -1 +1 @@\n-old\n+new\n same") == "REMOVED: old\nADDED: new"

    conn = connect()
    print("normalized:", normalize_all(conn))
    conn.close()
                        # close