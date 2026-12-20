"""Lincoln_University_courses.csv -> output/dev_courses_Lincoln_University.csv (30 project columns). No LLM.

Usage: python lu_build.py <courses.csv> <programme_map.csv> <out.csv> [<review.csv>]
University-wide rules (entry GPA, English, scholarships) are the blocks at the top: edit them there.
"""
import csv, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lu_parse import study_level as level  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'shared'))
from export_dev_courses import DEV_COURSE_CSV_COLUMNS as H  # noqa: E402  same columns as the shared export

SRC, MAP, OUT = sys.argv[1:4]
REVIEW = sys.argv[4] if len(sys.argv) > 4 else None
UNI = "Lincoln University"

# ---- University-wide rules (supplied by the operator, Dec 2026) ----
UG_ENTRY = ["Successful completion of Bangladesh Higher School Certificate (HSC) with a minimum GPA of 3.5 out of 5.0."]
UG_MIN = ("HSC", "3.5")
PG_ENTRY = ["Bangladesh bachelor's degree with a B average or better in the final year, roughly a CGPA of 2.75 to 3.0 on a 4.0 scale."]
PG_GPA = "3.0"
PGR_ENTRY = ["Bangladesh bachelor's degree with a B+ average or better, roughly a CGPA of 3.3 to 3.5 or above on a 4.0 scale (Master's by research and Honours)."]
PGR_GPA = "3.3"
UG_ENG = dict(lines=["IELTS (Academic): 6.0 overall with no band lower than 5.5",
                     "PTE Academic: 50 overall with no communicative skill lower than 42",
                     "TOEFL iBT: 60 overall with a minimum of 18 in Writing"],
              io="6.0", is_="5.5", to="60", ts="18", po="50", ps="42")
PG_ENG = dict(lines=["IELTS (Academic): 6.5 overall with no band lower than 6.0",
                     "PTE Academic: 58 overall with no communicative skill lower than 50",
                     "TOEFL iBT: 80 overall with at least 21 in Writing and 18 in Speaking"],
              io="6.5", is_="6.0", to="80", ts="18", po="58", ps="50")
UG_SCH = ("Lincoln University International Undergraduate Scholarship", "3000", [
    "Value: NZ$3,000.",
    "For academically proven international students who have not previously studied at Lincoln University.",
    "Applications must be received before the first day of the semester.",
    "Students of the highest academic ability may instead receive the Undergraduate Vice-Chancellor's Scholarship (NZ$5,000)."])
TM_B = """Master of Artificial Intelligence for Land Use; Master of Applied Computing; Master of Bioprotection;
Master of Business (Global Management and Marketing); Master of Business (Finance); Master of Environment and Agriculture;
Master of Environmental Policy and Management; Master of Fintech and Investment Management; Master of International Nature Conservation;
Master of Landscape Architecture; Master of Management in Agribusiness; Master of Natural Resources Management and Ecological Engineering;
Master of Parks Management; Master of Planning; Master of Precision Agriculture; Master of Professional Accounting (CPA);
Master of Science in Food Innovation; Master of Sport and Recreation Management; Master of Tourism Management"""
TM_A = """Master of Business (Global Management and Marketing); Master of Business (Finance); Master of Fintech and Investment Management;
Master of Management in Agribusiness; Master of Parks Management; Master of Professional Accounting (CPA);
Master of Sport and Recreation Management; Master of Tourism Management"""


def norm(s):
    s = re.sub(r"\(\s*\d+\s*credits\s*\)", "", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


TMB = {norm(x) for x in TM_B.split(";")}
TMA = {norm(x) for x in TM_A.split(";")}

# ---- Degree abbreviations ----
ABBR = {"bachelor of science": "BSc", "bachelor of commerce": "BCom", "bachelor of arts": "BA",
        "bachelor of agriculture": "BAgr", "bachelor of agricultural science": "BAgrSc",
        "bachelor of landscape architecture": "BLA", "master of landscape architecture": "MLA",
        "master of science": "MSc", "master of commerce": "MCom", "master of business administration": "MBA",
        "master of business": "MBus", "master of applied science": "MAppSc", "master of philosophy": "MPhil",
        "master of planning": "MPlan", "master of professional accounting": "MProfAcc",
        "doctor of philosophy": "PhD", "postgraduate diploma": "PGDip", "graduate diploma": "GradDip",
        "postgraduate certificate": "PGCert"}
ALLOWED = set("SSC HSC MSc BSc BA MA PhD MRes BEng LLM LLB MBA Foundation MEng MDes MFA MPH MMus MPA MArch MChem "
              "MMath DBA MBiomedSci MCh MCom MLA MNurs".split())
SMALL = {"of", "and", "in", "for", "the", "with", "&"}


def split_title(t):
    """-> (qualification, subject)"""
    t = re.sub(r"\s*\((?:PhD|R|CPA|\d+ credits)\)\s*$", "", t.strip())
    m = re.match(r"(.+?)\s+-\s+(.+?)(?:\s+Major)?$", t)            # Bachelor of Commerce - Marketing Major
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r"(.+?)\s*\((.+)\)$", t)                           # Bachelor of Commerce (Agriculture)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r"((?:Postgraduate|Graduate) (?:Diploma|Certificate)) in (.+)", t)
    if m:
        return m.group(1), m.group(2)
    m = re.match(r"(.+?) with Honours(?: in (.+))?$", t)
    if m:
        q = m.group(1)
        return t, m.group(2) or q.split(" of ", 1)[-1]
    return t, t.split(" of ", 1)[-1] if " of " in t else t


def degree(q):
    base = re.sub(r"\s+with Honours.*|\s+in .+$", "", q, flags=re.I).strip()
    k = base.lower()
    for name in sorted(ABBR, key=len, reverse=True):
        if k == name or k.startswith(name + " "):
            return ABBR[name]
    return "".join(w[0].upper() for w in re.findall(r"[A-Za-z]+", base) if w.lower() not in SMALL)


def months(d):
    m = re.search(r"([\d.]+)\s*years?", d or "", re.I)
    if m:
        return int(round(float(m.group(1)) * 12))
    m = re.search(r"(\d+)\s*months?", d or "", re.I)
    return int(m.group(1)) if m else None


def intakes(s):
    out = []
    for d in re.findall(r"\d{1,2}\s+([A-Za-z]{3})[a-z]*\s+(\d{4})", s or ""):
        v = f"{d[0].title()}-{d[1][2:]}"
        if v not in out:
            out.append(v)
    return ", ".join(out)


def slug(s):
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s.lower())).strip("_")


RULES = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))


def programme(title, subjects):
    t = title.lower()
    for r in RULES:
        if r["match"] == "title" and re.search(r["pattern"], t):
            return r["programmeName"]
    for s in [x.strip() for x in (subjects or "").split(";")]:
        for r in RULES:
            if r["match"] == "subject" and r["pattern"] == s:
                return r["programmeName"]
    return ""


rows, review = [], []
for x in csv.DictReader(open(SRC, encoding="utf-8-sig", newline="")):
    title = x["title"].strip()
    if not title or "study abroad" in (x["qualificationType"] or "").lower() or "exchange" in title.lower():
        continue
    lv = level(x["qualificationType"], title)
    q, sub = split_title(title)
    d = degree(q)
    cn = f"{q} in {sub}"
    m = months(x.get("duration"))
    rule_dur = False
    if m is None and d == "PhD":
        m, rule_dur = 36, True
    fee = ""
    if x.get("internationalFee"):
        f, cr = float(x["internationalFee"]), x.get("internationalFeeCredits") or ""
        fee = round(f * 120 / float(cr)) if cr and float(cr) > 0 else round(f)
    fdesc = []
    if x.get("internationalFee"):
        cr = x.get("internationalFeeCredits")
        tot = format(int(float(x["internationalFee"])), ",")
        yr = x.get("feeYear") or "2027"
        fdesc.append(f"Estimated international tuition fee ({yr}): NZ${tot}" + (f" for {cr} credits" if cr else ""))
        if cr and cr != "120":
            fdesc.append(f"Per 120-credit (full-time) year: NZ${format(fee, ',')}")
    fmeta = [{"subtitle": "Fees", "description": fdesc}] if fdesc else []
    if fee != "":
        fmeta.append({"subtitle": "Initial Deposit",
                      "description": [f"Initial deposit: NZ${format(fee, ',')} (the annual international tuition fee)"]})
    page_entry = [s.strip() for s in (x.get("entryText") or "").split("||")
                  if s.strip() and not s.strip().lower().startswith("if english")]
    if lv == "undergraduate":
        ent, eng, (mind, ming) = UG_ENTRY, UG_ENG, UG_MIN
    elif lv == "postgraduate":
        ent, eng, mind, ming = PG_ENTRY, PG_ENG, "", PG_GPA
    else:
        ent, eng, mind, ming = PGR_ENTRY, PG_ENG, "", PGR_GPA
    ameta = [{"subtitle": "Entry Requirements", "description": ent + page_entry},
             {"subtitle": "English Requirement", "description": eng["lines"]}]
    sn = sa = st = sm = ""
    if lv == "undergraduate":
        sn, sa, desc = UG_SCH
        st, sm = "AMOUNT", json.dumps([{"subtitle": "Scholarships", "description": desc}], ensure_ascii=False)
    elif norm(title) in TMB:
        sn, sa, st = "Taught Master Merit Scholarship", "10000", "AMOUNT"
        desc = ["Value: NZ$10,000 towards the overall cost of study, for students with a B average in the final year of their bachelor's degree."]
        if norm(title) in TMA:
            desc.append("Students with an A average in the final year of their bachelor's degree qualify for NZ$15,000.")
        desc.append("Available to international students.")
        sm = json.dumps([{"subtitle": "Scholarships", "description": desc}], ensure_ascii=False)
    pn = programme(title, x.get("subjects"))
    rows.append(dict(uniName=UNI, programmeName=pn, courseName=cn, minDegreeName=mind, minGpa=ming,
                     AcademicRequirementsMetaData=json.dumps(ameta, ensure_ascii=False), intakeInfo=intakes(x.get("startDates")),
                     courseDuration=m or "", tuitionFee=fee, currency="NZD", initialDeposit=fee,
                     feesMetaData=json.dumps(fmeta, ensure_ascii=False) if fmeta else "",
                     ieltsMinOverall=eng["io"], ieltsMinSection=eng["is_"], toeflMinOverall=eng["to"], toeflMinSection=eng["ts"],
                     pteMinOverall=eng["po"], pteMinSection=eng["ps"], scholarshipName=sn, scholarshipAmount=sa,
                     scholarshipType=st, scholarshipMetaData=sm, degreeName=d, courseUrlExternal=x["url"], studyLevel=lv))
    issues = []
    if d not in ALLOWED: issues.append(f"degreeName {d} not in standard list")
    if not pn: issues.append("no programmeName")
    if fee == "": issues.append("no international fee on page")
    if m is None: issues.append("no duration")
    if rule_dur: issues.append("duration 36 from rule")
    if issues:
        review.append([title, lv, d, pn, "; ".join(issues), x["url"]])

dup = [k for k, v in collections.Counter((r["degreeName"], r["courseName"]) for r in rows).items() if v > 1]
with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=H, restval="", lineterminator="\r\n"); w.writeheader(); w.writerows(rows)
if REVIEW:
    with open(REVIEW, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["title", "studyLevel", "degreeName", "programmeName", "issues", "url"]); w.writerows(review)
print(f"rows {len(rows)}; needs review {len(review)}; duplicate keys {dup}")
