"""Lincoln University HTML parsers (listing page + programme page). No network."""
import re
from bs4 import BeautifulSoup

BASE = "https://www.lincoln.ac.nz"


def _t(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def parse_listing(html):
    """Rows of the Programme Search results: url, title, subjects, qualificationType."""
    s = BeautifulSoup(html, "lxml")
    out = []
    for a in s.select("li a[href*='/programme-search/']"):
        h2 = a.find("h2")
        if not h2:
            continue  # nav links, not result rows
        href = a["href"]
        if href.startswith("/"):
            href = BASE + href
        subj = []
        for li in a.select("ul > li"):
            sp = li.find_all("span", recursive=False)
            if sp and _t(sp[-1]) != "|":
                subj.append(_t(sp[-1]))
        qual = a.select("p span span")
        out.append({
            "url": href.split("?")[0],
            "title": _t(h2),
            "subjects": "; ".join(subj),
            "qualificationType": _t(qual[-1]) if qual else "",
        })
    return out


def listing_total(html):
    m = re.search(r"out of\s*<span>(\d+)</span>", html)
    return int(m.group(1)) if m else None


def parse_programme(html):
    s = BeautifulSoup(html, "lxml")
    r = {"title": _t(s.select_one("h1"))}
    facts = s.select_one("ul.list-none.text-white") or s.select_one("div.bg-mid-blue ul")
    if facts:
        for li in facts.find_all("li", recursive=False):
            lab = _t(li.select_one("p.font-semibold"))
            vals = [_t(p) for p in li.select("p.m-0")]
            if lab.startswith("Upcoming start dates"):
                r["startDates"] = " | ".join(vals)
            elif lab == "Qualification":
                r["qualification"] = vals[0] if vals else ""
            elif lab == "Duration":
                r["duration"] = vals[0] if vals else ""
            elif lab == "Credits":
                r["credits"] = vals[0] if vals else ""
            elif lab == "Location":
                r["location"] = vals[0] if vals else ""
            elif lab.startswith("Fee estimate"):
                r["feeYear"] = (re.search(r"\d{4}", lab) or [""])[0]
                for v in vals:
                    m = re.match(r"(Domestic|International):\s*\$([\d,]+)\s*(?:\((\d+) credits\))?", v)
                    if m:
                        k = m.group(1).lower()
                        r[f"{k}Fee"] = m.group(2).replace(",", "")
                        r[f"{k}FeeCredits"] = m.group(3) or ""
    ent = s.select_one("#entry-requirements-tab")
    r["entryText"] = " || ".join(_t(li) for li in ent.select("li")) if ent else ""
    return r


def study_level(qtype, title):
    """Shared study level from the listing qualification type."""
    q = (qtype or "").lower()
    # Taught and Research Master's count as postgraduate (taught entry, B average, merit scholarship list).
    if q in ("phd", "honours") or q.startswith("research master") or (title or "").lower().startswith("doctor"):
        return "postgraduate_research"
    if q.startswith("bachelor") or (not q and (title or "").lower().startswith("bachelor")):
        return "undergraduate"
    return "postgraduate"


# Qualification types kept (the operator's Programme Search filter). The site ignores ?term6= on load,
# so the listing returns everything and we filter here.
KEEP_TYPES = {"bachelors", "graduate diplomas", "honours", "phd", "postgraduate diplomas", "research master's",
              "taught and research master's", "taught master's"}


def keep(qtype):
    return (qtype or "").strip().lower().replace("\u2019", "'") in KEEP_TYPES
