import csv

from pipeline.store import DB_PATH, connect

OUT = DB_PATH.parent / "documents.csv"

conn = connect()
cur = conn.execute("""SELECT source, doc_type, publication_date, labels, reason, title, html_url, abstract, status
                      FROM documents ORDER BY publication_date DESC""")
with open(OUT, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: Excel shows accents/dashes right
    w = csv.writer(f)
    w.writerow([col[0] for col in cur.description])  # header row from the SELECT
    w.writerows(cur)
print("Wrote", OUT)
conn.close()