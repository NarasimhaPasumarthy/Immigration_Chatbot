import json

import requests

LABELS = ["H-1B", "H-4", "F-1", "OPT", "STEM OPT", "CPT", "other", "not relevant"]
MODEL = "llama3.2:3b"          # swap for a bigger model later = one-word change
OLLAMA_URL = "http://localhost:11434/api/chat"

PROMPT = """You tag US immigration updates for people on H-1B, H-4, F-1, OPT, STEM OPT and CPT.
Allowed labels: {labels}
- Use every label that applies (an H-1B rule often affects H-4 too).
- F-1 = student/SEVIS/school news not specifically about OPT, STEM OPT or CPT.
- other = immigration news that affects none of those groups.
- not relevant = not about immigration at all.
First write one sentence: who is affected and how. Then pick labels that match that sentence; most documents need only 1 or 2.
Ignore website noise like "Updated:" dates.

Document:
{text}"""

# Forces Ollama to reply with exactly this JSON shape. "reason" first = it explains, then labels.
SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "labels": {"type": "array", "items": {"type": "string", "enum": LABELS}},
    },
    "required": ["reason", "labels"],
}


def tidy(labels):
    """Keep only allowed labels; if any specific one is present, drop other/not relevant."""
    labels = [l for l in LABELS if l in labels]
    specific = [l for l in labels if l not in ("other", "not relevant")]
    return specific or labels[:1] or ["other"]


def classify(text):
    resp = requests.post(OLLAMA_URL, json={
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT.format(labels=", ".join(LABELS), text=text[:4000])}],
        "format": SCHEMA,
        "stream": False,
        "options": {"temperature": 0},   # same input -> same answer
    }, timeout=300)
    resp.raise_for_status()
    result = json.loads(resp.json()["message"]["content"])
    result["labels"] = tidy(result.get("labels", []))
    return result


if __name__ == "__main__":
    assert tidy(["OPT", "other"]) == ["OPT"]
    assert tidy(["other", "not relevant"]) == ["other"]
    assert tidy(["made-up label"]) == ["other"]
    assert tidy([]) == ["other"]

    print(classify("Page changed: SEVIS What's New\n\nADDED: PDSO/DSO and RO/ARO Annual Verification Begins Tomorrow"))