"""University_of_Canterbury_courses.csv -> dev CSV (shared DEV_COURSE_CSV_COLUMNS). No LLM.

Usage: python uc_build.py <courses.csv> <programme_map.csv> <out.csv> [<review.csv>]
University-wide rules (entry GPA, English) are the blocks at the top: edit them there.
"""
import csv, json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "shared"))
from export_dev_courses import DEV_COURSE_CSV_COLUMNS as H  # noqa: E402  same columns as the shared export

SRC, MAP, OUT = sys.argv[1:4]
REVIEW = sys.argv[4] if len(sys.argv) > 4 else None
UNI = "University of Canterbury"

# ---- University-wide rules (supplied by the operator, Dec 2026) ----
UG_ENTRY = ["Completion of the Bangladesh Higher Secondary Certificate (HSC) or equivalent 12–13 years of schooling with strong "
            "academic results, typically a minimum GPA of 3.0 out of 4.0, or around 60% and above."]
UG_MIN = ("HSC", "3.0")
PG_ENTRY = ["A relevant 4-year Bangladesh bachelor's degree with a minimum CGPA of 2.70 to 3.00 out of 4.00 "
            "(or a final aggregate of roughly 60% and above)."]
PG_GPA = "2.7"
# Postgraduate minDegreeName (required by validate_dev_courses): BA for arts/humanities/law/education/social, else BSc.
BA_PROGRAMMES = {"Social Sciences", "Law", "Education", "Languages and Linguistics", "International Relations",
                 "Media and Journalism", "Music", "Fine Art", "Film Production"}
UG_ENG = dict(lines=["IELTS Academic: average score of 6.0, with a minimum of 5.5 in reading, writing, listening and speaking",
                     "PTE Academic: overall score of 50, with no communicative skills score below 42",
                     "TOEFL iBT (tests from 21 January 2026): Overall 4.0, Listening 3.0, Reading 3.5, Writing 3.0, Speaking 3.0",
                     "TOEFL iBT (tests before 21 January 2026): total minimum score of 80, with at least 19 in reading, writing, listening and speaking"],
              io="6.0", is_="5.5", to="4.0", ts="3.0", po="50", ps="42")
PG_ENG = dict(lines=["IELTS Academic: average score of 6.5, with a minimum of 6.0 in reading, writing, listening and speaking",
                     "PTE Academic: overall score of 58, with no communicative skills score below 50",
                     "TOEFL iBT (tests from 21 January 2026): Overall 4.5, Listening 3.5, Reading 3.5, Writing 4.0, Speaking 3.5",
                     "TOEFL iBT (tests before 21 January 2026): total minimum score of 90, minimum score of 19 in reading, writing, listening and speaking"],
              io="6.5", is_="6.0", to="4.5", ts="3.5", po="58", ps="50")
# Undergraduate scholarships open to citizens of Bangladesh (operator-supplied, Dec 2026).
# The row carries the larger award; both are described in scholarshipMetaData.
UG_SCH = ("Eamon Molloy Memorial Scholarship", "10000", [
    {"subtitle": "Eamon Molloy Memorial Scholarship", "description": [
        "Value: NZ$10,000 towards tuition fees and compulsory charges.",
        "Supports full-time undergraduate Asian students; open to citizens of Bangladesh (not NZ citizens or residence-class visa holders).",
        "Level of study: undergraduate, 2nd, 3rd or 4th year only, full-time, any discipline.",
        "Tenure: one year. Up to two awarded annually.",
        "Closing date: 11:59 pm (NZT) 31 March (applications open about 8 weeks before)."]},
    {"subtitle": "Ah Nua Scholarship", "description": [
        "Value: NZ$5,000.",
        "Supports undergraduate Asian and Pacific/Pasifika students experiencing financial and/or personal hardship; open to full-fee-paying international students who are citizens of Bangladesh.",
        "Level of study: full-time, third or fourth year of an undergraduate degree.",
        "Tenure: one year. One awarded annually.",
        "Applications open 1 Sep 2026; deadline 31 Oct 2026 11:59 PM (NZT)."]}])
INTAKE_YEAR = "27"   # next intake year shown on intakeInfo (Feb-27, Jul-27 ...)

ABBR = {"bachelor of arts": "BA", "bachelor of commerce": "BCom", "bachelor of science": "BSc", "bachelor of laws": "LLB",
        "bachelor of engineering": "BEng", "bachelor of fine arts": "BFA", "bachelor of music": "BMus",
        "bachelor of computer science": "BCompSc", "bachelor of data science": "BDataSc",
        "master of arts": "MA", "master of science": "MSc", "master of commerce": "MCom", "master of laws": "LLM",
        "master of business administration": "MBA", "executive master of business administration": "MBA",
        "master of engineering": "MEng", "master of fine arts": "MFA", "master of music": "MMus",
        "master of public health": "MPH", "master of education": "MEd", "doctor of philosophy": "PhD",
        "doctor of musical arts": "DMA", "master of professional accounting": "MProfAcc"}
ALLOWED = set("SSC HSC MSc BSc BA MA PhD MRes BEng LLM LLB MBA Foundation MEng MDes MFA MPH MMus MPA MArch MChem "
              "MMath DBA MBiomedSci MCh MCom MLA MNurs".split())
SMALL = {"of", "and", "in", "for", "the", "with", "&", "|"}


def degree(title):
    base = re.sub(r"\s*\(.*?\)\s*|\s+with Honours.*", " ", title, flags=re.I).strip()
    base = re.sub(r"\s+[–-]\s+.*$", "", base).strip()
    k = base.lower()
    for name in sorted(ABBR, key=len, reverse=True):
        if k == name or k.startswith(name + " "):
            # "Master of Engineering in Fire Engineering" -> MEng, but "Master of Engineering Management" -> initials
            rest = k[len(name):].strip()
            if not rest or rest.startswith("in "):
                return ABBR[name]
    return "".join(w[0].upper() for w in re.findall(r"[A-Za-zĀ-ž]+", base) if w.lower() not in SMALL)


def course_name(title):
    t = re.sub(r"\s*\((Thesis|Applied)\)\s*$", r" (\1)", title.strip())
    m = re.match(r"(.+?) in (.+)$", t)
    if m and not t.lower().startswith("master of arts in"):
        return t
    if " of " in t:
        q, sub = t.split(" of ", 1)
        sub = re.sub(r"\s+with Honours$", "", sub)
        return f"{t} in {sub}"
    return t


def months(d):
    d = (d or "").lower()
    m = re.search(r"([\d.]+)\s*(?:to|–|-)\s*([\d.]+)\s*(years?|months)", d) or re.search(r"([\d.]+)()\s*(years?|months)", d)
    if not m:
        return None
    v = float(m.group(2) or m.group(1))   # ranges: use the upper full-time figure
    return int(round(v * 12)) if m.group(3).startswith("year") else int(round(v))


MON = {"january": "Jan", "february": "Feb", "march": "Mar", "april": "Apr", "may": "May", "june": "Jun", "july": "Jul",
       "august": "Aug", "september": "Sep", "october": "Oct", "november": "Nov", "december": "Dec"}


def intakes(s):
    s = (s or "").lower()
    if "any month" in s:
        return ", ".join(f"{v}-{INTAKE_YEAR}" for v in MON.values())
    out = [f"{MON[w]}-{INTAKE_YEAR}" for w in re.findall(r"[a-z]+", s) if w in MON]
    return ", ".join(dict.fromkeys(out))


RULES = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))


def programme(title):
    t = title.lower()
    for r in RULES:
        if re.search(r["pattern"], t):
            return r["programmeName"]
    return ""


rows, review, dropped = [], [], []
for x in csv.DictReader(open(SRC, encoding="utf-8-sig", newline="")):
    title = x["title"].strip()
    if not title:
        continue
    if x.get("intlNotAvailable") or "not open to new enrolments" in (x.get("start") or "").lower():
        dropped.append(title)
        continue
    lv = x["studyLevel"]
    d, cn, pn = degree(title), course_name(title), programme(title)
    m = months(x.get("duration"))
    fee = ""
    if x.get("internationalFee"):
        f, pts = float(x["internationalFee"]), x.get("feePoints") or ""
        fee = round(f * 120 / float(pts)) if pts and float(pts) > 0 else round(f)
    fdesc = []
    if x.get("internationalFee"):
        yr = x.get("feeYear") or "2027"
        amt = x.get("internationalFeeRange") or format(int(float(x["internationalFee"])), ",")
        fdesc.append(f"Estimated international tuition fee ({yr}): NZ${amt} for {x.get('feePoints') or '120'} points"
                     + (" (subject-dependent)" if x.get("internationalFeeRange") else ""))
        if x.get("feePoints") and x["feePoints"] != "120":
            fdesc.append(f"Per 120 points (one full-time year): NZ${format(fee, ',')}")
    fmeta = [{"subtitle": "Fees", "description": fdesc}] if fdesc else []
    if fee != "":
        fmeta.append({"subtitle": "Initial Deposit",
                      "description": [f"Initial deposit: NZ${format(fee, ',')} (the annual international tuition fee)"]})
    page = [s.strip() for s in re.split(r"(?<=\.)\s+(?=If English is not your first language)", x.get("entryText") or "")
            if s.strip() and not s.strip().lower().startswith("if english")]
    if lv == "undergraduate":
        ent, eng, (mind, ming) = UG_ENTRY, UG_ENG, UG_MIN
    else:
        ent, eng, ming = PG_ENTRY, PG_ENG, PG_GPA
        mind = "BA" if pn in BA_PROGRAMMES else "BSc"
    ameta = [{"subtitle": "Entry Requirements", "description": ent + page},
             {"subtitle": "English Requirement", "description": eng["lines"]}]
    rows.append(dict(uniName=UNI, programmeName=pn, courseName=cn, minDegreeName=mind, minGpa=ming,
                     AcademicRequirementsMetaData=json.dumps(ameta, ensure_ascii=False), intakeInfo=intakes(x.get("start")),
                     courseDuration=m or "", tuitionFee=fee, currency="NZD", initialDeposit=fee,
                     feesMetaData=json.dumps(fmeta, ensure_ascii=False) if fmeta else "",
                     ieltsMinOverall=eng["io"], ieltsMinSection=eng["is_"], toeflMinOverall=eng["to"], toeflMinSection=eng["ts"],
                     pteMinOverall=eng["po"], pteMinSection=eng["ps"], degreeName=d,
                     **(dict(scholarshipName=UG_SCH[0], scholarshipAmount=UG_SCH[1], scholarshipType="AMOUNT",
                             scholarshipMetaData=json.dumps(UG_SCH[2], ensure_ascii=False)) if lv == "undergraduate" else {}), courseUrlExternal=x["url"], studyLevel=lv))
    issues = []
    if d not in ALLOWED: issues.append(f"degreeName {d} not in standard list")
    if not pn: issues.append("no programmeName")
    if fee == "": issues.append("no international fee on page")
    if m is None: issues.append("no duration")
    if not intakes(x.get("start")): issues.append(f"no intake ({x.get('start') or 'no start date on page'})")
    if x.get("internationalFeeRange"): issues.append("fee is a range; upper value used")
    if issues:
        review.append([title, lv, d, pn, "; ".join(issues), x["url"]])

dup = [k for k, v in collections.Counter((r["degreeName"], r["courseName"]) for r in rows).items() if v > 1]
with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=H, restval="", lineterminator="\r\n"); w.writeheader(); w.writerows(rows)
if REVIEW:
    with open(REVIEW, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["title", "studyLevel", "degreeName", "programmeName", "issues", "url"]); w.writerows(review)
print(f"rows {len(rows)}; dropped (closed to international students or new enrolments) {dropped}; needs review {len(review)}; duplicates {dup}")
