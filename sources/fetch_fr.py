import requests

# Federal Register API: free, no API key needed
URL = "https://www.federalregister.gov/api/v1/documents.json"

# Query A: immigration-specific agencies (notices, forms, fees, TPS)
AGENCIES = [
    "u-s-citizenship-and-immigration-services",  # H-1B, H-4, OPT, STEM OPT, green card
    "executive-office-for-immigration-review",   # immigration courts
    "u-s-immigration-and-customs-enforcement",   # SEVP: OPT, STEM OPT, CPT
    "employment-and-training-administration",    # H-1B LCA, PERM (use the slug YOU found)
    "state-department",                          # visas, Visa Bulletin-related notices
]


def fetch(filters):
    """Run one Federal Register query and return the list of documents."""
    params = filters + [("order", "newest"), ("per_page", 50)]
    resp = requests.get(URL, params=params, timeout=30)
    resp.raise_for_status()  # stop with an error if the request failed
    return resp.json()["results"]


def fetch_all():
    """Query A (agencies) + Query B (8 CFR), with duplicates removed."""
    by_agency = fetch([("conditions[agencies][]", a) for a in AGENCIES])
    by_cfr = fetch([("conditions[cfr][title]", 8)])  # Query B: every immigration rule
    # same document_number = same document, so a dict drops duplicates
    docs = {d["document_number"]: d for d in by_agency + by_cfr}
    return list(docs.values())


if __name__ == "__main__":
    docs = fetch_all()
    print("Unique docs:", len(docs))
    for d in docs:
        print(d["publication_date"], "|", d["type"], "|", d["title"])
        print("   ", d["html_url"])