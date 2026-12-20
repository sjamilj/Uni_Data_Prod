"""University of Canterbury HTML/XML parsers. No network."""
import re
from bs4 import BeautifulSoup

BASE = "https://www.canterbury.ac.nz"
SITEMAP = BASE + "/content/uoc-main-site/language-master/en.sitemap.study-academic-study-qualifications-sitemap.xml"
QUAL_PREFIX = BASE + "/study/academic-study/qualifications/"

# Operator scope (Dec 2026): keep bachelor's (incl. honours), master's, professional master's, doctorates.
# Removed: Ako BTchLn, certificates, graduate/postgraduate diplomas and certificates, sub-degree diplomas.
NOT_COURSES = {"bachelor-of-arts-specialisations"}


def _t(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def sitemap_urls(xml):
    return [u.strip() for u in re.findall(r"<loc>([^<]+)</loc>", xml) if u.strip().startswith(QUAL_PREFIX)]


def keep_url(url):
    s = url.rstrip("/").rsplit("/", 1)[-1]
    if s in NOT_COURSES or s.startswith("ako-") or s.endswith("-specialisations"):
        return False
    return s.startswith(("bachelor-", "master-", "professional-master-", "doctor-"))


def _accordion(soup, title, qual=""):
    """Text of an accordion panel. On UC pages the h3 header wraps the whole panel."""
    for h in soup.select("h3.cmp-accordion__header"):
        t = _t(h)
        if t.lower().startswith(title.lower() + " keyboard_arrow_down"):
            body = t.split("keyboard_arrow_down", 1)[1].strip()
            if qual and body.startswith(qual):
                body = body[len(qual):].strip()
            return body
    return ""


def parse_qualification(html):
    s = BeautifulSoup(html, "lxml")
    title = _t(s.find("h1"))
    text = _t(s)
    r = {"title": title}
    m = re.search(r"Degree Structure - Start\s+(.+?)\s+POINTS\b", text)
    r["start"] = m.group(1).strip() if m else ""
    m = re.search(r"\bPOINTS\s+(\d+)", text)
    r["points"] = m.group(1) if m else ""
    m = re.search(r"Degree Structure - Duration\s+(.+?)(?=\s+(?:Overview|[A-Z][a-z]+ of |Entry requirements|Fees\b|$))", text)
    r["duration"] = m.group(1).strip() if m else ""
    fees = _accordion(s, "Fees", title)
    r["feesText"] = fees
    parts = re.split(r"\bInternational(?: students)?\b", fees, maxsplit=1)
    intl = parts[1] if len(parts) > 1 else ""
    r["intlNotAvailable"] = "1" if re.search(r"not available to international", fees + " " + intl, re.I) else ""
    for yr in ("2027", "2026", "2028"):
        m = re.search(yr + r"[^$]*?:\s*\$([\d,]+)(?:\s*-\s*\$([\d,]+))?[^$]*?(?:\((\d+)\s*points\)|per\s+(\d+)\s*points)", intl)
        if m:
            r["feeYear"] = yr
            r["internationalFee"] = (m.group(2) or m.group(1)).replace(",", "")
            r["internationalFeeRange"] = f"{m.group(1)} - {m.group(2)}" if m.group(2) else ""
            r["feePoints"] = m.group(3) or m.group(4)
            break
    ent = _accordion(s, "Entry requirements", title)
    r["entryText"] = re.split(r"\s+(?:For the full entry requirements|How to apply)b", ent)[0].strip()
    return r


def study_level(title, duration=""):
    t = (title or "").lower()
    if t.startswith("doctor"):
        return "postgraduate_research"
    if t.startswith(("master", "professional master")):
        return "postgraduate"
    if "with honours" in t and re.match(r"\s*(1 year|12 months|one year)", (duration or "").lower()):
        return "postgraduate"   # 1-year honours after a bachelor's; 4-year honours are first degrees
    return "undergraduate"
