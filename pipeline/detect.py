import difflib
import hashlib
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from pipeline.store import connect, save_docs

HEADERS = {"User-Agent": "Mozilla/5.0 (reg-monitor learning project)"}
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

# Pages to watch: label -> URL (use the URLs that worked in your browser)
PAGES = {
    "OPT": "https://www.uscis.gov/working-in-the-united-states/students-and-exchange-visitors/optional-practical-training-opt-for-f-1-students",
    "STEM OPT": "https://www.uscis.gov/working-in-the-united-states/students-and-exchange-visitors/optional-practical-training-extension-for-stem-students-stem-opt",
    "H-4 EAD": "https://www.uscis.gov/working-in-the-united-states/temporary-workers/h-1b-specialty-occupations/employment-authorization-for-certain-h-4-dependent-spouses",
    "H-1B": "https://www.uscis.gov/working-in-the-united-states/h-1b-specialty-occupations",
    "SEVIS What's New": "https://www.ice.gov/sevis/whats-new",
        "H-4 EAD Policy Manual": "https://www.uscis.gov/policy-manual/volume-10-part-b-chapter-2",
}

SNAPSHOT_SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    url        TEXT PRIMARY KEY,
    hash       TEXT,
    text       TEXT,
    checked_at TEXT
)
"""


def page_text(url):
    """Download a page and return only its main readable text."""
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    main = soup.find("main") or soup.body
    for tag in main(["script", "style", "nav"]):  # drop menus/code that change often
        tag.decompose()
    return main.get_text("\n", strip=True)


def check(conn, label, url):
    text = page_text(url)
    new_hash = hashlib.sha256(text.encode()).hexdigest()
    row = conn.execute("SELECT hash, text FROM snapshots WHERE url = ?", (url,)).fetchone()
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("INSERT OR REPLACE INTO snapshots VALUES (?, ?, ?, ?)", (url, new_hash, text, now))
    conn.commit()

    if row is None:
        return "baseline saved"
    if row[0] == new_hash:
        return "no change"

    old_text = row[1]
    diff = "\n".join(difflib.unified_diff(
        old_text.splitlines(), text.splitlines(), "before", "after", lineterm="", n=1))
    (RAW_DIR / f"{new_hash[:12]}.diff").write_text(diff, encoding="utf-8")
    save_docs(conn, [{
        "document_number": f"{url}#{new_hash[:12]}",  # one row per version of the page
        "title": f"Page changed: {label}",
        "type": "Page Change",
        "publication_date": now[:10],
        "html_url": url,
        "abstract": diff[:2000],  # shortcut: first 2000 chars only; full diff is in data\raw
    }], "page_watch")
    return "CHANGED"


if __name__ == "__main__":
    conn = connect()
    conn.execute(SNAPSHOT_SCHEMA)
    for label, url in PAGES.items():
        try:
            print(f"{label}: {check(conn, label, url)}")
        except requests.RequestException as e:
            print(f"{label}: FAILED ({e})")  # one bad page shouldn't stop the others
    conn.close()