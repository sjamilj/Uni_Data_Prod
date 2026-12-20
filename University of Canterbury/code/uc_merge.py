"""Merge the shared LLM export with the Canterbury rules build.

Usage: python uc_merge.py <llm_export.csv> <rules.csv> <out.csv>
- Rule fields (university-wide entry, English, scholarship, deposit, currency) always come from the rules build.
- Every other field keeps the LLM value; blanks are filled from the rules build (page quick facts).
- Courses the LLM did not extract are added from the rules build.
"""
import csv, sys

LLM, RULES, OUT = sys.argv[1:4]
RULE_FIELDS = ["minDegreeName", "minGpa", "AcademicRequirementsMetaData", "ieltsMinOverall", "ieltsMinSection",
               "toeflMinOverall", "toeflMinSection", "pteMinOverall", "pteMinSection", "scholarshipName",
               "scholarshipAmount", "scholarshipType", "scholarshipMetaData", "initialDeposit", "currency"]


def key(u):
    return (u or "").strip().lower().split("?")[0].rstrip("/")


def read(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


cols, llm = read(LLM)
rcols, rules = read(RULES)
by_url = {key(r["courseUrlExternal"]): r for r in rules}
seen, out, filled = set(), [], 0
for row in llm:
    k = key(row.get("courseUrlExternal"))
    rule = by_url.get(k)
    if rule:
        seen.add(k)
        for c in cols:
            if c in RULE_FIELDS or not (row.get(c) or "").strip():
                if (row.get(c) or "") != (rule.get(c) or ""):
                    filled += 1
                row[c] = rule.get(c, "")
    out.append(row)
added = [{c: r.get(c, "") for c in cols} for k, r in by_url.items() if k not in seen]
out += added
with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\r\n")
    w.writeheader()
    w.writerows(out)
print(f"merged: {len(llm)} LLM rows, {filled} cells set from rules, {len(added)} rows added from rules -> {OUT}")
