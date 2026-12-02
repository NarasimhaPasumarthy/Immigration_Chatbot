"""Score classify() against documents whose right answer we already know."""
from pipeline.classify import MODEL, classify
from pipeline.store import connect

# document_number -> the labels a careful human would give. REVIEW THESE: you are the expert.
CASES = {
    "2026-17324": ["H-1B"],            # Fee for Certain H-1B Petitions
    "2026-16231": ["H-1B"],            # 9-11 Response and Biometric Entry-Exit Fee for H-1B and L-1
    "2026-20660": ["F-1", "OPT"],      # Optional Practical Training Fees
    "2026-14439": ["F-1"],             # Fixed Time Period of Admission ... Academic Students
    "https://www.ice.gov/sevis/whats-new#965b8402c028": ["F-1"],   # today's SEVIS change
    "2026-15190": ["other"],           # Affirmative Asylum Referrals Without Interview
    "2026-03595": ["other"],           # Employment Authorization Reform for Asylum Applicants
    "2026-12542": ["other"],           # Naturalization Application Fee Adjustments
    "2026-20016": ["other"],           # EB-5 Fee Rule (green card, not our 6 groups)
    "2026-23978": ["not relevant"],    # Unemployment tax certifications
}



conn = connect()
right = 0
CASES.update({num: labels.split(", ") for num, labels in conn.execute(
    "SELECT document_number, labels FROM documents WHERE status IN ('approved', 'corrected')")})
for num, expected in CASES.items():
    text = conn.execute("SELECT clean_text FROM documents WHERE document_number = ?", (num,)).fetchone()[0]
    got = classify(text)["labels"]
    ok = sorted(got) == sorted(expected)   # sorted: order of labels doesn't matter
    right += ok                            # True counts as 1, False as 0
    print("OK  " if ok else "MISS", num[-30:], "expected", expected, "got", got)
conn.close()
print(f"{MODEL} score: {right}/{len(CASES)}")