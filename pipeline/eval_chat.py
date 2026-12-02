"""Score the chatbot: did retrieval find the right page, and does the answer contain the key fact?"""
from pipeline.chat import ANSWER, REWRITE, llm, load_sources, retrieve
from pipeline.store import connect

# (question, part of the URL that must be retrieved or None, phrase the answer must contain)
CASES = [
    ("When can I apply for post-completion OPT?",           "opt-for-f-1-students",  "90 days"),
    ("How long is the STEM OPT extension?",                 "stem-opt",              "24-month"),
    ("Can my H-4 wife get a work permit?",                  "h-4-dependent-spouses", "I-140"),
    ("How many days of unemployment are allowed on STEM OPT?", "stem-opt",           "150"),
    ("How do I apply for a US tourist visa?",               None,                    "have that in my sources"),  # must refuse
]

conn = connect()
sources = load_sources(conn)
conn.close()

src_ok = ans_ok = 0
for q, url_part, phrase in CASES:
    hits = retrieve(sources, llm(REWRITE.format(q=q)))
    found = url_part is None or any(url_part in u for u, _ in hits)
    context = "\n\n---\n\n".join(f"[{u}]\n{p}" for u, p in hits)
    answer = llm(ANSWER.format(sources=context, q=q)) if hits else "I don't have that in my sources."
    good = phrase.lower() in answer.lower()
    src_ok += found
    ans_ok += good
    print(f"{'SRC ok' if found else 'SRC MISS'} | {'ANS ok' if good else 'ANS MISS'} | {q}")
    if not good:
        print("   answer was:", answer[:200].replace("\n", " "))   # show why, so you can judge it
print(f"\nretrieval {src_ok}/{len(CASES)}   answers {ans_ok}/{len(CASES)}")