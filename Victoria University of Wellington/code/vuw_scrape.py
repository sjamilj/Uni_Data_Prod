import csv, json, os, sys, time, random
from datetime import datetime
import requests
from bs4 import BeautifulSoup

D = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INP = os.path.join(D, "Victoria_University_of_Wellington_courses.csv")
PROG = os.path.join(D, "_vuw_progress.json")
COLS = ["studyLevel", "subject", "qualificationName", "degreeAbbreviation", "duration",
        "location", "points", "workload", "type", "intakeInfo", "subjectUrl"]
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-NZ,en;q=0.9"}
BAN = ("diploma", "certificate", "online")

with open(INP, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
subj = {}
for r in rows:
    subj.setdefault(r["subjectUrl"], (r["studyLevel"], r["subject"]))

prog = json.load(open(PROG, encoding="utf-8")) if os.path.exists(PROG) else {}

def txt(el):
    return el.get_text(" ", strip=True) if el else ""

def fmt(d):
    try:
        return datetime.strptime(d.strip(), "%d %b %Y").strftime("%b-%y")
    except ValueError:
        return ""

def parse(html):
    s = BeautifulSoup(html, "lxml")
    opts = []
    for h2 in s.select("h2.study-options-subjects__title-en"):
        box = h2
        while box is not None and not box.select_one(".study-options-subjects__stats"):
            box = box.parent
        if box is None:
            continue
        title = txt(h2)
        name, _, abbr = title.partition("—")
        stats = {st.get("data-stat"): txt(st.select_one(".study-options-subjects__stat-value"))
                 for st in box.select(".study-options-subjects__stat")}
        dates = box.select_one(".study-options-subjects__dates-international")
        if not dates or not dates.select(".study-options-subjects__date-row"):
            dates = box.select_one(".study-options-subjects__dates-domestic")
        intake = []
        if dates:
            for row in dates.select(".study-options-subjects__date-row"):
                for col in row.select(".study-options-subjects__date-col"):
                    if txt(col.select_one(".study-options-subjects__date-label")) == "Start study":
                        v = fmt(txt(col.select_one(".study-options-subjects__date-value")))
                        if v and v not in intake:
                            intake.append(v)
        opts.append({"qualificationName": name.strip(), "degreeAbbreviation": abbr.strip(),
                     "tags": [txt(t) for t in box.select(".study-options-subjects__tag")],
                     "duration": stats.get("duration", ""), "location": stats.get("location", ""),
                     "levelOfStudy": stats.get("levelOfStudy", ""), "points": stats.get("points", ""),
                     "workload": stats.get("workload", ""), "type": stats.get("type", ""),
                     "intakeInfo": ", ".join(intake)})
    return {"status": "ok", "hasSection": "Study options" in s.get_text() and bool(opts), "options": opts}

todo = [u for u in subj if u not in prog]
print(f"{len(subj)} unique URLs, {len(todo)} to fetch", flush=True)
sess = requests.Session()
for n, u in enumerate(todo, 1):
    res = None
    for attempt in range(3):
        try:
            r = sess.get(u, headers=H, timeout=60)
            if r.status_code == 404:
                res = {"status": "notfound", "code": 404}; break
            if r.status_code == 200:
                res = parse(r.text); break
            res = {"status": "error", "code": r.status_code}
        except Exception as e:
            res = {"status": "error", "code": str(e)[:200]}
        time.sleep(2 * (attempt + 1))
    prog[u] = res
    print(n, res["status"], len(res.get("options", [])), u, flush=True)
    if n % 20 == 0:
        json.dump(prog, open(PROG, "w", encoding="utf-8"), ensure_ascii=False)
    time.sleep(1)
json.dump(prog, open(PROG, "w", encoding="utf-8"), ensure_ascii=False)

# outputs
found, removed, failed, nosec = [], [], [], []
for u, (lvl, sname) in subj.items():
    p = prog[u]
    if p["status"] != "ok":
        failed.append({"subjectUrl": u, "subject": sname, "status": p["status"], "code": p.get("code", "")})
        continue
    if not p["options"]:
        nosec.append(sname)
    for o in p["options"]:
        row = {"studyLevel": lvl, "subject": sname, "subjectUrl": u,
               **{k: o[k] for k in COLS if k in o}}
        (removed if any(b in o["qualificationName"].lower() for b in BAN) else found).append(row)

def w(name, cols, data):
    with open(os.path.join(D, name), "w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerows(data)

w("VUW_degrees_found.csv", COLS, found)
w("VUW_degrees_removed.csv", COLS, removed)
w("VUW_failed_pages.csv", ["subjectUrl", "subject", "status", "code"], failed)

key = lambda r: (r["subjectUrl"], r["qualificationName"].strip().lower())
inp_keys = {key(r) for r in rows}
page_keys = {key(r) for r in found}
okurls = {u for u, p in prog.items() if p["status"] == "ok"}
diff = []
for r in found:
    if key(r) not in inp_keys:
        diff.append({"diffType": "on_page_missing_from_csv", **{c: r[c] for c in COLS}})
for r in rows:
    if r["subjectUrl"] in okurls and key(r) not in page_keys:
        diff.append({"diffType": "in_csv_not_on_page", "studyLevel": r["studyLevel"], "subject": r["subject"],
                     "qualificationName": r["qualificationName"], "degreeAbbreviation": r["degreeAbbreviation"],
                     "subjectUrl": r["subjectUrl"]})
w("VUW_degrees_diff.csv", ["diffType"] + COLS, diff)

print("\n=== SUMMARY ===")
print("pages opened:", sum(1 for p in prog.values() if p["status"] in ("ok",)) + len(failed))
print("pages ok:", len(okurls), "| pages failed:", len(failed))
print("rows found:", len(found), "| rows removed:", len(removed))
print("diff on_page_missing_from_csv:", sum(d["diffType"] == "on_page_missing_from_csv" for d in diff),
      "| in_csv_not_on_page:", sum(d["diffType"] == "in_csv_not_on_page" for d in diff))
print("no Study options section:", nosec)
random.seed(7)
for u in random.sample(sorted(okurls), 5):
    print("\n#", subj[u][1], u)
    for r in found:
        if r["subjectUrl"] == u:
            print("  ", r["qualificationName"], "|", r["degreeAbbreviation"], "|", r["duration"], "|", r["points"],
                  "|", r["workload"], "|", r["type"], "|", r["intakeInfo"])
