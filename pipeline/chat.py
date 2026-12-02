"""Step 9: command-line chatbot over your monitored sources (RAG). Type 'quit' to exit."""
import os

import requests

from pipeline.classify import API_URL, MODEL   # importing classify also loads .env
from pipeline.store import connect

CHUNK = 1200   # characters per piece of page text

REWRITE = """Turn this US immigration question into 3-8 search keywords as they would appear on USCIS pages.
Example: "can my wife work" -> "H-4 EAD employment authorization spouse". Reply with keywords only.
Question: {q}"""

ANSWER = """Answer the question using ONLY the sources below.
If they do not contain the answer, say exactly: "I don't have that in my sources."
Cite the source URL for each fact. End with: "Not legal advice - verify with USCIS or an attorney."

Sources:
{sources}

Question: {q}"""


def chunks(text, size=CHUNK):
    """Split text into ~size-character pieces, cutting only at line breaks so sentences stay whole."""
    out, cur = [], ""
    for line in text.splitlines():
        if cur and len(cur) + len(line) > size:
            out.append(cur)
            cur = ""
        cur += line + "\n"
    if cur:
        out.append(cur)
    return out


def load_sources(conn):
    """(url, text) pairs: chunked official pages + human-reviewed updates only."""
    src = [(url, piece) for url, text in conn.execute("SELECT url, text FROM snapshots") for piece in chunks(text)]
    src += [(u, f"{t}\nWhy it matters: {r}") for u, t, r in conn.execute(
        "SELECT html_url, clean_text, reason FROM documents WHERE status IN ('approved', 'corrected')")]
    return src


def retrieve(sources, keywords, k=4):
    """Score each piece by how often the keywords appear; return the top k with a score > 0."""
    words = [w.lower() for w in keywords.split() if len(w) > 1]
    scored = [(sum(p.lower().count(w) for w in words), url, p) for url, p in sources]
    scored.sort(key=lambda x: -x[0])
    return [(u, p) for s, u, p in scored[:k] if s > 0]


def llm(prompt):
    resp = requests.post(API_URL, headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}, json={
        "model": MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": 0}, timeout=60)
    if not resp.ok:
        raise RuntimeError(f"OpenAI {resp.status_code}: {resp.text}")
    return resp.json()["choices"][0]["message"]["content"]


if __name__ == "__main__":
    assert chunks("a\nb\nc", size=3) == ["a\nb\n", "c\n"]
    assert retrieve([("u1", "H-4 EAD rules"), ("u2", "nothing")], "h-4 ead") == [("u1", "H-4 EAD rules")]

    conn = connect()
    sources = load_sources(conn)
    conn.close()
    print(f"Loaded {len(sources)} source pieces. Ask a question, or 'quit'.\n")

    while True:
        q = input("You> ").strip()
        if q.lower() in ("", "quit", "exit"):
            break
        keywords = llm(REWRITE.format(q=q))
        hits = retrieve(sources, keywords)
        print(f"  (searched: {keywords} -> {len(hits)} sources)")
        if not hits:
            print("Bot> I don't have that in my sources.\n")
            continue
        context = "\n\n---\n\n".join(f"[{u}]\n{p}" for u, p in hits)
        print("Bot>", llm(ANSWER.format(sources=context, q=q)), "\n")