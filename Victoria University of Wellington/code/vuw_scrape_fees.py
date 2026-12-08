"""VUW: real degrees per subject (step 1) + international tuition fee per qualification (step 2).

Run:  python vuw_scrape_fees.py [uni_folder]
Resumable: progress in _vuw_subjects_v2.json and _vuw_quals.json (delete to start fresh).
"""
import csv, json, os, re, sys, time, random
from collections import defaultdict
from datetime import datetime
import requests
from bs4 import BeautifulSoup

if len(sys.argv) > 2 and sys.argv[1] == "--code-dir":  # dashboard: uni folder = parent of code/
    D = os.path.dirname(os.path.abspath(sys.argv[2].rstrip("/\\")))
else:
    D = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INP = os.path.join(D, "Victoria_University_of_Wellington_courses.csv")
SPROG = os.path.join(D, "_vuw_subjects_v2.json")
QPROG = os.path.join(D, "_vuw_quals.json")
COLS = ["studyLevel", "subject", "qualificationName", "degreeAbbreviation", "duration", "location",
        "points", "workload", "type", "intakeInfo", "qualificationUrl", "subjectUrl"]
FEECOLS = ["qualificationUrl", "qualificationName", "pathway", "duration", "points", "workload", "type", "internationalAllowed",
           "tuitionFeeNZD", "studentServicesFeePerYearNZD", "feeNote", "feeSource", "feeShownText", "metaFeesInternationalNZD",
           "entryAcademicBangladesh", "entryEnglishBangladesh"]
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-NZ,en;q=0.9"}
BAN = ("diploma", "certificate", "online")
sess = requests.Session()


def txt(el):
    return el.get_text(" ", strip=True) if el else ""


def num(s):
    m = re.search(r"[\d,]+(?:\.\d+)?", s or "")
    if not m:
        return ""
    v = float(m.group().replace(",", ""))
    return str(int(v)) if v == int(v) else str(v)


def mon(d):
    try:
        return datetime.strptime(d.strip(), "%d %b %Y").strftime("%b-%y")
    except ValueError:
        return ""


def fetch(u):
    res = None
    for attempt in range(3):
        try:
            r = sess.get(u, headers=H, timeout=60)
            if r.status_code == 404:
                return None, {"status": "notfound", "code": 404}
            if r.status_code == 200:
                return r.text, None
            res = {"status": "error", "code": r.status_code}
        except Exception as e:
            res = {"status": "error", "code": str(e)[:200]}
        time.sleep(2 * (attempt + 1))
    return None, res


def intl_workload(st_el):
    v = st_el.select_one('[data-workload-international]') if st_el else None
    return (v.get("data-workload-international") or "").strip() if v else ""


def parse_subject(html):
    s = BeautifulSoup(html, "lxml")
    opts = []
    for h2 in s.select("h2.study-options-subjects__title-en"):
        box = h2
        while box is not None and not box.select_one(".study-options-subjects__stats"):
            box = box.parent
        if box is None:
            continue
        name, _, abbr = txt(h2).partition("—")
        stats = {st.get("data-stat"): txt(st.select_one(".study-options-subjects__stat-value"))
                 for st in box.select(".study-options-subjects__stat")}
        wl = intl_workload(box.select_one('[data-stat="workload"]')) or stats.get("workload", "")
        a = box.select_one("a.study-options-subjects__cta-btn")
        dates = box.select_one(".study-options-subjects__dates-international")
        if not dates or not dates.select(".study-options-subjects__date-row"):
            dates = box.select_one(".study-options-subjects__dates-domestic")
        intake = []
        for row in (dates.select(".study-options-subjects__date-row") if dates else []):
            for col in row.select(".study-options-subjects__date-col"):
                if txt(col.select_one(".study-options-subjects__date-label")) == "Start study":
                    v = mon(txt(col.select_one(".study-options-subjects__date-value")))
                    if v and v not in intake:
                        intake.append(v)
        opts.append({"qualificationName": name.strip(), "degreeAbbreviation": abbr.strip(),
                     "duration": stats.get("duration", ""), "location": stats.get("location", ""),
                     "points": stats.get("points", ""), "workload": wl,
                     "type": stats.get("type", ""), "intakeInfo": ", ".join(intake),
                     "qualificationUrl": (a.get("href") or "").strip() if a else ""})
    return {"status": "ok", "options": opts}


def html_text(h):
    return BeautifulSoup(h or "", "lxml").get_text("\n", strip=True)


def bd_entry(sec):
    """Entry requirements an international student from Bangladesh sees, following the site's main.js logic."""
    level = (sec.get("data-level-of-study") or "").strip()
    code = (sec.get("data-qualification-code") or "").strip().upper()
    try:
        countries = json.loads(sec.get("data-countries") or "[]")
    except ValueError:
        countries = []
    try:
        eng = json.loads(sec.get("data-english-requirements") or "[]")
    except ValueError:
        eng = []
    bd = next((c for c in countries if (c.get("countryCode") or "").upper() == "BD"), None)
    if bd is None and level == "Undergraduate":
        bd = next((c for c in countries if (c.get("countryCode") or "").upper() == "DEFAULT"), None)
    if level not in ("Undergraduate", "Postgraduate") or (bd is None and level != "Postgraduate"):
        return "", ""
    # academic
    if level == "Postgraduate":
        raw = sec.get("data-domestic-entry-requirements") or ""
        try:
            raw = json.loads(raw)
        except ValueError:
            pass
        if isinstance(raw, str) and "%" in raw:
            from urllib.parse import unquote_plus
            raw = unquote_plus(raw)
        academic = html_text(raw) if isinstance(raw, str) else ""
    else:
        academic = (bd or {}).get("undergraduateAcademicRequirement") or ""
    # english (only shown if the country has an English requirement)
    english = ""
    if bd and (bd.get("undergraduateEnglishRequirement") or "").strip():
        own = next((e for e in eng if (e.get("code") or "").strip().upper() == code), None)
        if own and (own.get("requirement") or "").strip():
            english = own["requirement"]
        elif level == "Postgraduate":
            pg = next((e for e in eng if (e.get("requirementId") or "").strip() == "postgraduate"), None)
            english = (pg or {}).get("requirement") or ""
        else:
            english = bd["undergraduateEnglishRequirement"]
    return academic.strip(), english.strip()


def parse_qual(html):
    s = BeautifulSoup(html, "lxml")
    entry = {(sec.get("data-qualification-code") or "").strip().upper(): bd_entry(sec)
             for sec in s.select("section.entry-requirements")}
    title = txt(s.select_one("h1"))
    blocks = []
    for box in s.select("[data-qualification-code]"):
        head = box.select_one(".study-options-key-details__heading")
        if not head:
            continue
        stats = {st.get("data-stat"): txt(st.select_one(".study-options-key-details__stat-value"))
                 for st in box.select(".study-options-key-details__stat")}
        fee_el = box.select_one('[data-fee-amount="international"]')
        fee = num(txt(fee_el))
        if fee in ("", "0"):  # box shows $0.00 / nothing -> not shown
            fee = ""
        intl = box.select_one('[data-fee-mode="international"]')
        sub = txt(intl.select_one(".study-options-key-details__fees-subtitle")) if intl else ""
        ssf = txt(intl.select_one(".study-options-key-details__fees-breakdown")) if intl else ""
        m = re.search(r"NZ\$\s*([\d,.]+)", ssf)
        hd = txt(head)
        ac, en = entry.get((box.get("data-qualification-code") or "").strip().upper(), ("", ""))
        blocks.append({"entryAcademicBangladesh": ac, "entryEnglishBangladesh": en,"pathway": hd.split("—", 1)[1] if "—" in hd else "",
                       "duration": stats.get("duration", ""), "points": stats.get("points", ""),
                       "workload": intl_workload(box.select_one('[data-stat="workload"]')) or stats.get("workload", ""),
                       "type": stats.get("type", ""),
                       "internationalAllowed": box.get("data-international-applications-allowed", ""),
                       "tuitionFeeNZD": fee, "feeShownText": txt(fee_el), "feeLabel": sub,
                       "studentServicesFeePerYearNZD": num(m.group(1)) if m else ""})
    meta = s.select_one('meta[name="fees_international"]')
    lev = s.select_one('meta[name="fee_levies"]')
    mfee = num(meta.get("content", "")) if meta else ""
    mlev = num(lev.get("content", "")) if lev else ""
    # International only. Visible At-a-glance value first; if not shown, use the page's hidden metadata.
    for b in blocks:
        b["feeSource"] = "visible" if b["tuitionFeeNZD"] else ""
        if not b["tuitionFeeNZD"] and mfee not in ("", "0"):
            b["tuitionFeeNZD"], b["feeSource"] = mfee, "hidden meta fees_international"
        if not b["studentServicesFeePerYearNZD"] and mlev not in ("", "0"):
            b["studentServicesFeePerYearNZD"] = mlev
            b["feeSource"] += ("; " if b["feeSource"] else "") + "SSF from hidden meta fee_levies"
    return {"status": "ok", "title": title, "blocks": blocks,
            "metaFeesInternational": mfee, "metaFeeLevies": mlev}


def crawl(urls, prog, path, parser, label):
    todo = [u for u in urls if u not in prog]
    print(f"[{label}] {len(urls)} unique URLs, {len(todo)} to fetch", flush=True)
    for n, u in enumerate(todo, 1):
        html, err = fetch(u)
        prog[u] = err if err else parser(html)
        print(label, n, prog[u]["status"], u, flush=True)
        if n % 20 == 0:
            json.dump(prog, open(path, "w", encoding="utf-8"), ensure_ascii=False)
        time.sleep(1)
    json.dump(prog, open(path, "w", encoding="utf-8"), ensure_ascii=False)


def w(name, cols, data):
    with open(os.path.join(D, name), "w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(data)


# ---------------- Step 1 ----------------
with open(INP, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
subj = {}
for r in rows:
    subj.setdefault(r["subjectUrl"], (r["studyLevel"], r["subject"]))
sprog = json.load(open(SPROG, encoding="utf-8")) if os.path.exists(SPROG) else {}
crawl(list(subj), sprog, SPROG, parse_subject, "subject")

found, removed, failed, nosec = [], [], [], []
for u, (lvl, sname) in subj.items():
    p = sprog[u]
    if p["status"] != "ok":
        failed.append({"pageType": "subject", "url": u, "name": sname, "status": p["status"], "code": p.get("code", "")})
        continue
    if not p["options"]:
        nosec.append(sname)
    for o in p["options"]:
        row = {"studyLevel": lvl, "subject": sname, "subjectUrl": u, **o}
        (removed if any(b in o["qualificationName"].lower() for b in BAN) else found).append(row)
w("VUW_degrees_found.csv", COLS, found)
w("VUW_degrees_removed.csv", COLS, removed)

key = lambda r: (r["subjectUrl"], r["qualificationName"].strip().lower())
inp_keys, page_keys = {key(r) for r in rows}, {key(r) for r in found}
okurls = {u for u, p in sprog.items() if p["status"] == "ok"}
diff = [{"diffType": "on_page_missing_from_csv", **r} for r in found if key(r) not in inp_keys]
diff += [{"diffType": "in_csv_not_on_page", **{c: r.get(c, "") for c in COLS}}
         for r in rows if r["subjectUrl"] in okurls and key(r) not in page_keys]
w("VUW_degrees_diff.csv", ["diffType"] + COLS, diff)

# ---------------- Step 2 ----------------
qurls = sorted({r["qualificationUrl"] for r in found if "/study/sq/qualifications/" in r["qualificationUrl"]})
badlinks = [r for r in found if "/study/sq/qualifications/" not in r["qualificationUrl"]]
qprog = json.load(open(QPROG, encoding="utf-8")) if os.path.exists(QPROG) else {}
crawl(qurls, qprog, QPROG, parse_qual, "qual")

qname = {}
for r in found:
    if r["qualificationUrl"]:
        qname.setdefault(r["qualificationUrl"], r["qualificationName"])
fees, nofee, qfee, qentry = [], [], {}, {}
for u in qurls:
    p = qprog[u]
    if p["status"] != "ok":
        failed.append({"pageType": "qualification", "url": u, "name": "", "status": p["status"], "code": p.get("code", "")})
        continue
    for b in p["blocks"]:
        lab = b["feeLabel"].lower()
        basis = ("full programme, 2027 estimate" if "full programme" in lab
                 else "per year, estimate" if "per year" in lab else b["feeLabel"])
        fees.append({"qualificationUrl": u, "qualificationName": qname[u], **b,
                     "feeNote": (basis + (", from hidden page data" if "hidden meta fees" in b["feeSource"] else "")) if b["tuitionFeeNZD"] else f"no fee shown in At a glance ({b['feeShownText']}, {b['feeLabel']})",
                     "metaFeesInternationalNZD": p.get("metaFeesInternational", "")})
    tf = {b["tuitionFeeNZD"] for b in p["blocks"] if b["tuitionFeeNZD"]}
    ss = {b["studentServicesFeePerYearNZD"] for b in p["blocks"] if b["studentServicesFeePerYearNZD"]}
    if not tf:
        nofee.append(f'{qname[u]} ({u})')
    notes = [x for x, d in (("tuition fee", tf), ("student services fee", ss)) if len(d) > 1]
    bases = {f["feeNote"] for f in fees if f["qualificationUrl"] == u and f["tuitionFeeNZD"]}
    note = "; ".join(sorted(bases)) if len(tf) == 1 else ""
    if notes:
        note = (note + "; " if note else "") + " and ".join(notes) + " differs by pathway, see VUW_qualification_fees.csv"
    qfee[u] = (tf.pop() if len(tf) == 1 else "", ss.pop() if len(ss) == 1 else "", note)
    ent = {}
    for k in ("entryAcademicBangladesh", "entryEnglishBangladesh"):
        vals = [(b["pathway"], b[k]) for b in p["blocks"] if b[k]]
        if len({v for _, v in vals}) <= 1:
            ent[k] = vals[0][1] if vals else ""
        else:
            ent[k] = "\n\n".join(f"[{pw or 'pathway'}]\n{v}" for pw, v in vals)
    qentry[u] = ent
w("VUW_qualification_fees.csv", FEECOLS, fees)
w("VUW_failed_pages.csv", ["pageType", "url", "name", "status", "code"], failed)

merged = []
for r in found:
    tf, ss, note = qfee.get(r["qualificationUrl"], ("", "", ""))
    merged.append({**r, "tuitionFeeNZD": tf, "studentServicesFeePerYearNZD": ss, "feeNote": note,
                   **qentry.get(r["qualificationUrl"], {})})
w("VUW_courses_with_fees.csv", COLS + ["tuitionFeeNZD", "studentServicesFeePerYearNZD", "feeNote",
                                       "entryAcademicBangladesh", "entryEnglishBangladesh"], merged)

# ---------------- Checks ----------------
print("\n=== FEE-BY-SUBJECT CHECK ===")
by_q = defaultdict(list)
for r in found:
    if r["qualificationUrl"]:
        by_q[r["qualificationUrl"]].append(r)
shared = sorted(by_q, key=lambda q: -len(by_q[q]))[0]
print("Qualification shared by", len(by_q[shared]), "subjects:", shared)
for r in by_q[shared][:3]:
    print("  ", r["subject"], "-> links to", r["qualificationUrl"], "| fee", qfee.get(shared, ("",))[0])
print("Subject pages carry no fee; all subjects link to the same qualification URL, so fee cannot vary by subject.")

sf = sum(f["pageType"] == "subject" for f in failed)
qf = sum(f["pageType"] == "qualification" for f in failed)
print("\n=== SUMMARY ===")
print(f"subject pages opened: {len(subj)} | failed: {sf}")
print(f"qualification pages opened: {len(qurls)} | failed: {qf}")
print(f"rows found: {len(found)} | rows removed: {len(removed)}")
print("options whose link is missing or not a qualification page (no fee looked up):")
for r in badlinks:
    print(f"   {r['subject']} | {r['qualificationName']} | {r['qualificationUrl'] or '(no link)'}")
print("fee basis counts:", dict(__import__("collections").Counter(f["feeNote"].split(" (")[0] for f in fees)))
print(f"diff on_page_missing_from_csv: {sum(d['diffType'] == 'on_page_missing_from_csv' for d in diff)}"
      f" | in_csv_not_on_page: {sum(d['diffType'] == 'in_csv_not_on_page' for d in diff)}")
print(f"qualifications with fee differing by pathway: {sum(1 for v in qfee.values() if 'differs' in v[2])}")
print("no Study options section:", nosec)
print("qualifications with no fee shown:", nofee)
random.seed(11)
print("\n=== 5 RANDOM ROWS ===")
for r in random.sample(merged, 5):
    print(f'  {r["subject"]} | {r["qualificationName"]} ({r["degreeAbbreviation"]}) | fee NZ${r["tuitionFeeNZD"]} '
          f'| SSF NZ${r["studentServicesFeePerYearNZD"]}/yr | {r["qualificationUrl"]}')
