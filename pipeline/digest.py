"""Step 8: weekly Markdown digest of human-reviewed visa updates."""
from datetime import date, timedelta

from pipeline.store import DB_PATH, connect

DAYS = 7
GROUPS = ["H-1B", "H-4", "F-1", "OPT", "STEM OPT", "CPT"]   # one section per visa group


def build_digest(conn, days=DAYS):
    since = (date.today() - timedelta(days=days)).isoformat()      # e.g. "2026-11-24"
    rows = conn.execute("""SELECT publication_date, title, html_url, labels, reason FROM documents
                           WHERE status IN ('approved', 'corrected') AND publication_date >= ?
                           ORDER BY publication_date DESC""", (since,)).fetchall()
    lines = [f"# Immigration updates since {since}", "",
             "_Auto-generated, human-reviewed labels. Not legal advice._", ""]
    for group in GROUPS:
        items = [r for r in rows if group in r[3].split(", ")]     # exact label match, not substring
        if items:
            lines += [f"## {group} ({len(items)})", ""]
            lines += [f"- **{d}** [{t}]({u})  \n  {why}" for d, t, u, _, why in items]
            lines.append("")
    if len(lines) == 4:                                            # only the header was written
        lines.append("No reviewed visa updates in this period.")
    return "\n".join(lines)


if __name__ == "__main__":
    conn = connect()
    out = DB_PATH.parent / f"digest_{date.today().isoformat()}.md"
    out.write_text(build_digest(conn), encoding="utf-8")
    conn.close()
    print("Wrote", out)