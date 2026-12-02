# Regulatory Monitoring Pipeline: US Immigration (learning project)

This is a hands-on build, one step at a time. The focus visas are **H-1B, H-4 / H-4 EAD, F-1, OPT, STEM OPT and CPT**.

**Rule for any AI helping: teach, don't automate.** Give the smallest code for the current step, the expected output and one exercise, then wait for my output before moving on.

**Not legal advice.** Human review stays in the loop.

## Pipeline

```
SOURCES ─► [1] INGEST ─► [2] STORE (SQLite) ─► [3] DETECT page changes ─► [5] NORMALIZE
        ─► [6] LLM CLASSIFY ─► [7] HUMAN REVIEW ─► [8] DIGEST ─► [9] CHATBOT (RAG)
```

All steps share one database, `data/monitor.db`. Each step reads what the previous one wrote, adds its own column, and only processes rows that still need work:

| Step | Picks rows where... | Adds |
|---|---|---|
| store | not in DB yet (`INSERT OR IGNORE`) | the row |
| normalize | `clean_text IS NULL` | `clean_text` |
| classify | `labels IS NULL` | `labels`, `reason` |
| review | `status = 'new'` and has visa labels | `status` = approved / corrected |
| digest | `status IN ('approved','corrected')`, last 7 days | Markdown file |

So re-running costs nothing (`normalized: 0`, `classified: 0`), and a failed row is retried next run.

## Files

| File | Status | What it does |
|---|---|---|
| `sources/fetch_fr.py` | done | Federal Register API. Query A = 5 agencies, Query B = 8 CFR title. `fetch_all()` dedupes by `document_number` |
| `sources/fetch_uscis_news.py` | done | USCIS "All News" RSS (`/news/rss-feed/59144`) via feedparser |
| `sources/fetch_visa_bulletin.py` | empty | not started (green card, later) |
| `pipeline/store.py` | done | SQLite `data/monitor.db`, table `documents`. Runs all sources |
| `pipeline/detect.py` | done | Snapshots 6 pages (OPT, STEM OPT, H-4 EAD, H-1B, SEVIS What's New, Policy Manual), hash + difflib; a change becomes a `page_watch` row, full diff in `data/raw/` |
| `pipeline/normalize.py` | done | `clean()` turns HTML entities (`&nbsp;`) into text; `diff_to_text()` keeps only `REMOVED:` / `ADDED:` lines; fills `clean_text` = title + body |
| `pipeline/classify.py` | done | gpt-4o-mini via OpenAI API (`requests`, JSON schema). `tidy()` enforces fixed rules in code. Fills `labels` + `reason` |
| `pipeline/eval_classify.py` | done | Scores classify against hand-written `CASES` plus every reviewed row |
| `pipeline/review.py` | done | CLI: `a` = approve, `e` = edit labels, `s` = skip, `q` = quit. Run by hand, **not** in the .bat |
| `pipeline/export.py` | done | `documents` table → `data/documents.csv` for Excel (incl. labels, reason) |
| `pipeline/digest.py` | done | `data/digest_YYYY-MM-DD.md`: reviewed updates from the last 7 days, grouped by visa |
| `pipeline/chat.py` | in progress | CLI chatbot (RAG): rewrite question → keyword-retrieve chunks → answer only from sources |
| `pipeline/eval_chat.py` | in progress | Scores chat: was the fact retrieved? does the answer contain it? does it refuse off-topic? |
| `run_pipeline.bat` | done | store → detect → normalize → classify → export, all logged to `data/run.log` |

## How to run (cmd, from `reg_monitor`, venv active)

```
.venv\Scripts\activate          :: prompt must show (.venv)
run_pipeline.bat                :: whole pipeline; then: type data\run.log
python -m pipeline.review       :: weekly: approve/correct visa labels
python -m pipeline.digest       :: weekly summary -> data\digest_<date>.md
python -m pipeline.chat         :: ask questions
python -m pipeline.eval_classify
python -m pipeline.eval_chat
```

- Never run `python run_pipeline.bat`; a `.bat` runs on its own.
- Close `documents.csv` in Excel before running, or export fails with `PermissionError` (the DB is unaffected).
- The OpenAI key lives in `reg_monitor\.env` as `OPENAI_API_KEY=...`. `classify.py` loads it with stdlib code; it's never in code or chat.

## Setup notes

- **venv:** Windows Smart App Control blocks uv's downloaded Python (`os error 4551`). Use the official one:
  `"C:\Users\Sunny\AppData\Local\Programs\Python\Python312\python.exe" -m venv .venv`, then `pip install -r requirements.txt` (plain pip, not `uv pip`). Check `.venv\pyvenv.cfg` has no `uv =` line.
- **cmd quoting:** inside `python -c "..."`, don't use `\"`. Use single quotes and `?` placeholders.

## Results so far

- **Data:** 351 documents (99 Federal Register, 250 USCIS news, 2 page changes); all normalized and classified.
- **Classification:** only 32 of 351 (about 9%) concern the 6 visa groups. 32 reviewed, 5 corrected.
- **Model eval** (same test set, growing as I review):
  - llama3.2:3b (Ollama, local): **4/10**. Too weak: tagged asylum/naturalization as H-4.
  - gpt-4o-mini: **10/10**, then **about 32/36** after reviewed cases were added.
  - Two runs with no changes gave the same score with *different* misses, so the score is about **±2**. Small differences mean nothing.
- **First real catch:** 2026-12-01, SEVIS "PDSO/DSO and RO/ARO Annual Verification" → labelled F-1.
- **Chatbot (first eval):** retrieval 5/5 but answers 2/5. All 3 misses were refusals, no hallucinations. The cause was a retrieval check that was too weak (page, not fact).

## Decisions so far

- No keyword queries at the source (FR `conditions[term]` matched "status" → endangered species). The LLM tags topics in Step 6 instead.
- Keep noisy agencies (ETA, State Dept): missing a rule is worse than noise. Step 6 filters.
- `labor-department` and `homeland-security-department` removed: umbrella agencies, too noisy.
- **Normalize never deletes rows.** Normalize fixes format; classify judges meaning.
- **Labels:** H-1B, H-4, F-1, OPT, STEM OPT, CPT, other, not relevant. Multiple allowed, and the model gives a reason first, then labels.
- **OPT / STEM OPT / CPT always imply F-1.** Enforced in `tidy()` (code), not the prompt. Fixed facts go in code; judgment goes in the prompt.
- **H-4 policy:** H-1B employer fees and petition paperwork = H-1B only. Status, extensions, validity, approval/denial, green card steps (PERM, I-140, AC21) or spouses/dependents = H-1B + H-4.
- **Form renewals "without change"** and immigration-agency admin notices = `other` (not `not relevant`).
- Only **human-reviewed** documents reach the digest and the chatbot.
- Chatbot answers **only from sources** and says "I don't have that in my sources" otherwise.
- The SEVIS What's New archive (about 100k chars of old notices and stats) is excluded from chat sources; its *new* items still arrive as reviewed page-change rows.

## Lessons learned

- **Measure, don't guess.** One example looked fine; the eval showed 4/10.
- **Change one thing per run.** Changing prompt and answer key together made a score drop unexplainable.
- For every miss, ask: **is the model wrong, the answer key wrong, or is there not enough information?** Only the first needs a prompt change.
- **An eval is only as good as its check.** "Right page retrieved" passed while the fact was missing.
- **Test data leaks.** The fake OPT change from Exercise 4.5 ended up in the digest; it was deleted.
- Read an API error's **response body**, not just the status code.

## Open items

- [ ] **`.gitignore` is empty.** Add `.env`, `.venv/` and `data/` before any `git push`.
- [ ] **Restore the H-4 rule line in the `classify.py` prompt.** It was overwritten; run the eval twice after.
- [ ] `chat.py`: strip quotes from keywords; exclude the SEVIS archive from `load_sources`.
- [ ] `eval_chat.py`: retrieval check must require the fact inside a retrieved chunk.
- [ ] Test-set gaps: no CPT cases, few H-4 cases.
- [ ] One-line USCIS alerts are too thin to classify reliably → maybe fetch the full page text.
- [ ] Gap: Presidential proclamations (travel bans) not monitored.
- [ ] Step 10: schedule `run_pipeline.bat` in Windows Task Scheduler.
- [ ] Later: MCP server (`search_updates` tool), so Claude Code / Desktop can use the data. ChatGPT would need a remote (hosted) server.
