"""Step 7: human review of visa-related labels. a=approve  e=edit  s=skip  q=quit"""
from pipeline.classify import LABELS, tidy
from pipeline.store import connect


def parse_labels(typed):
    """'h-1b, H-4' -> ['H-1B', 'H-4']. Returns None if any label is unknown (typo)."""
    by_lower = {l.lower(): l for l in LABELS}
    picked = [by_lower.get(p.strip().lower()) for p in typed.split(",") if p.strip()]
    if not picked or None in picked:
        return None
    return tidy(picked)          # same rules as the model, e.g. OPT -> also F-1


def review(conn):
    rows = conn.execute("""SELECT document_number, title, labels, reason, html_url, clean_text
                           FROM documents
                           WHERE status = 'new' AND labels NOT IN ('other', 'not relevant')
                           ORDER BY publication_date DESC""").fetchall()
    print(f"{len(rows)} to review.  a=approve  e=edit labels  s=skip  q=quit\n")
    for num, title, labels, reason, url, text in rows:
        print("=" * 70)
        print(title)
        print(url)
        print("-" * 70)
        print(text[:800])
        print("-" * 70)
        print("LABELS:", labels)
        print("REASON:", reason)
        while True:                                   # keep asking until a valid answer
            choice = input("[a/e/s/q] > ").strip().lower()
            if choice == "a":
                conn.execute("UPDATE documents SET status = 'approved' WHERE document_number = ?", (num,))
            elif choice == "e":
                new = parse_labels(input(f"labels ({', '.join(LABELS)}): "))
                if new is None:
                    print("Unknown label - check spelling and try again.")
                    continue
                conn.execute("UPDATE documents SET labels = ?, status = 'corrected' WHERE document_number = ?",
                             (", ".join(new), num))
            elif choice == "q":
                return
            elif choice != "s":
                continue                              # anything else: ask again
            conn.commit()
            break


if __name__ == "__main__":
    assert parse_labels("h-1b, H-4") == ["H-1B", "H-4"]
    assert parse_labels("opt") == ["F-1", "OPT"]
    assert parse_labels("H-1B, foo") is None
    assert parse_labels("  ") is None

    conn = connect()
    review(conn)
    conn.close()