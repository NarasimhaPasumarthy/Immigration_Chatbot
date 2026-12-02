import json
import os


import requests

from pipeline.store import connect
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"   # reg_monitor\.env


def load_env():
    """Copy KEY=value lines from reg_monitor\\.env into os.environ."""
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):      # skip blank lines and # comments
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env()

LABELS = ["H-1B", "H-4", "F-1", "OPT", "STEM OPT", "CPT", "other", "not relevant"]

MODEL = "gpt-4o-mini"   # cheap + good at this; check your account's model list for newer cheap ones
API_URL = "https://api.openai.com/v1/chat/completions"

PROMPT = """You tag US immigration updates for people on H-1B, H-4, F-1, OPT, STEM OPT and CPT.
Allowed labels: {labels}
- Green card steps (PERM, I-140, AC21) count as green card progress. Form renewals "without change" are paperwork: use other.
- F-1 = student/SEVIS/school news not specifically about OPT, STEM OPT or CPT.
-Immigration-agency paperwork and admin notices are "other", not "not relevant".
- other = immigration news that affects none of those groups.
- not relevant = not about immigration at all.
First write one sentence: who is affected and how. Then pick labels that match that sentence; most documents need only 1 or 2.
Ignore website noise like "Updated:" dates.

Document:
{text}"""


SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "labels": {"type": "array", "items": {"type": "string", "enum": LABELS}},
    },
    "required": ["reason", "labels"],
    "additionalProperties": False,   # OpenAI's strict mode requires this
}


def tidy(labels):
    """Keep only allowed labels; if any specific one is present, drop other/not relevant."""
    if any(l in labels for l in ("OPT", "STEM OPT", "CPT")):
        labels = list(labels) + ["F-1"]      # OPT, STEM OPT and CPT are all F-1 students
    labels = [l for l in LABELS if l in labels]
    specific = [l for l in labels if l not in ("other", "not relevant")]
    return specific or labels[:1] or ["other"]


def classify(text):
    resp = requests.post(API_URL, headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}, json={
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT.format(labels=", ".join(LABELS), text=text[:4000])}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "tags", "strict": True, "schema": SCHEMA}},
        "temperature": 0,
    }, timeout=60)
    resp.raise_for_status()
    result = json.loads(resp.json()["choices"][0]["message"]["content"])
    result["labels"] = tidy(result.get("labels", []))
    return result

def classify_all(conn):
    """Label every document that has clean text but no labels yet. Returns # done."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(documents)")]
    for col in ("labels", "reason"):
        if col not in cols:
            conn.execute(f"ALTER TABLE documents ADD COLUMN {col} TEXT")

    rows = conn.execute(
        "SELECT document_number, clean_text FROM documents WHERE labels IS NULL AND clean_text IS NOT NULL").fetchall()
    done = 0
    for num, text in rows:
        try:
            result = classify(text)
        except (requests.RequestException, RuntimeError, KeyError, ValueError) as e:
            print(f"skipped {num}: {e}")   # stays NULL, so the next run retries it
            continue
        conn.execute("UPDATE documents SET labels = ?, reason = ? WHERE document_number = ?",
                     (", ".join(result["labels"]), result["reason"], num))
        conn.commit()   # save after every row: a crash at row 200 keeps the first 199
        done += 1
    return done


if __name__ == "__main__":
    assert tidy(["OPT", "other"]) == ["F-1", "OPT"]
    assert tidy(["CPT", "F-1"]) == ["F-1", "CPT"]
    assert tidy(["other", "not relevant"]) == ["other"]
    assert tidy(["made-up label"]) == ["other"]
    assert tidy([]) == ["other"]

    conn = connect()
    print("classified:", classify_all(conn))
    conn.close()