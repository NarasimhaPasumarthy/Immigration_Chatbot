import time

import feedparser
import requests

FEED_URL = "https://www.uscis.gov/news/rss-feed/59144"  # USCIS "All News"
HEADERS = {"User-Agent": "Mozilla/5.0 (reg-monitor learning project)"}


def fetch_all():
    """Return USCIS news items in the same shape as Federal Register docs."""
    resp = requests.get(FEED_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)

    docs = []
    for e in feed.entries:
        published = e.get("published_parsed")
        docs.append({
            "document_number": e.link,  # RSS has no ID number; the link is unique
            "title": e.title,
            "type": "News",
            "publication_date": time.strftime("%Y-%m-%d", published) if published else None,
            "html_url": e.link,
            "abstract": e.get("summary"),
        })
    return docs


if __name__ == "__main__":
    docs = fetch_all()
    print("USCIS news items:", len(docs))
    for d in docs[:10]:
        print(d["publication_date"], "|", d["title"])