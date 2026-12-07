"""University of Otago course HTML and markdown cleanup.

Otago qualification pages keep duration, fees and start dates in a
``dl.qualification-info-bar__list`` definition list. ``preprocess_course_html_uni``
rewrites it into a ``div.otago-key-facts`` list whose lines match the Stage 1
parser contract (``**Duration:**``, ``International students: NZ$...``,
``- **Start date:** March 2027``). ``COURSE_CLEAN_BLOCKS`` selects that div.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

_SHARED = Path(__file__).resolve().parents[2] / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from course_markdown_cleanup import main

_MONTHS = (
    "January|February|March|April|May|June|July|August|September|October|November|December"
)


def _text(node) -> str:
    text = " ".join(node.stripped_strings) if node else ""
    text = text.replace("\xa0", " ").replace("�", " ")
    return re.sub(r"\s+", " ", text).strip()


def _start_dates(value: str) -> str:
    """'Semester 1 2027: 1 March Semester 2 2027: 12 July' -> 'March 2027, July 2027'."""
    found: list[str] = []
    for chunk in re.split(r"(?=\b(?:Semester|Summer School|Trimester|Term)\b)", value, flags=re.I):
        year = re.search(r"\b((?:19|20)\d{2})\b", chunk)
        month = re.search(rf"\b({_MONTHS})\b", chunk, re.I)
        if year and month:
            found.append(f"{month.group(1).title()} {year.group(1)}")
    if not found:
        # Fallback: any "Month YYYY" / "D Month YYYY" tokens.
        found = [
            f"{m.title()} {y}" for m, y in re.findall(rf"\b({_MONTHS})\s+((?:19|20)\d{{2}})\b", value, re.I)
        ]
    return ", ".join(dict.fromkeys(found))


def _international_fee(dd) -> str:
    """Return the international fee text from the Estimated fees <dd>."""
    full = _text(dd)
    match = re.search(
        r"International fee(?:\s*((?:19|20)\d{2}))?\s*:\s*(NZ\s*\$\s*[\d,]+(?:\s*[-–]\s*(?:NZ\s*)?\$?\s*[\d,]+)?)",
        full,
        re.I,
    )
    if not match:
        return ""
    amount = re.sub(r"NZ\s*\$\s*", "NZ$", match.group(2))
    year = f", {match.group(1)}" if match.group(1) else ""
    return f"{amount} (estimated annual fee{year})"


def _copy_admission_regulation(soup: BeautifulSoup) -> None:
    """Copy the regulations' 'Admission to the Programme' clause into div.otago-admission.

    Postgraduate pages have no entry-requirements tab; their academic entry
    criteria live only in the formal regulations list.
    """
    if soup.select_one(".otago-admission"):
        return
    for heading in soup.find_all("h3"):
        title = _text(heading).casefold()
        if not (title.startswith("admission to the programme") or title == "admission"):
            continue
        container = heading.find_parent("li") or heading.parent
        clone = BeautifulSoup(str(container), "html.parser")
        root = clone.find(True)
        if root is None:
            continue
        for h in root.find_all("h3"):
            h.decompose()
        block = soup.new_tag("div")
        block["class"] = ["otago-admission"]
        for child in list(root.children):
            block.append(child)
        heading_parent = soup.select_one(".qualification-info-bar") or soup.body
        if heading_parent is not None:
            heading_parent.append(block)
        return


def preprocess_course_html_uni(soup: BeautifulSoup) -> None:
    """Rewrite the qualification info bar into parser-friendly key facts."""
    _copy_admission_regulation(soup)
    info_list = soup.select_one("dl.qualification-info-bar__list")
    if not info_list:
        return
    facts: list[tuple[str, str]] = []
    for section in info_list.select(".qualification-info-bar__section"):
        dt = section.select_one("dt")
        dd = section.select_one("dd")
        if not dt or not dd:
            continue
        for tooltip in dt.select(".qualification-info-bar__tooltip"):
            tooltip.decompose()
        label = _text(dt).rstrip(":").casefold()
        if label == "estimated fees":
            fee = _international_fee(dd)
            if fee:
                facts.append(("International students", fee))
        elif label == "start dates":
            dates = _start_dates(_text(dd))
            if dates:
                facts.append(("Start date", dates))
        elif label == "duration":
            value = _text(dd)
            if value:
                facts.append(("Duration", value))
        else:
            value = _text(dd)
            if value:
                facts.append((_text(dt).rstrip(":"), value))
    if not facts:
        return

    block = soup.new_tag("div")
    block["class"] = ["otago-key-facts"]
    ul = soup.new_tag("ul")
    for label, value in facts:
        li = soup.new_tag("li")
        if label == "International students":
            # Plain label: the NZ fee parser expects "International students: NZ$..."
            li.string = f"{label}: {value}"
        else:
            strong = soup.new_tag("strong")
            strong.string = f"{label}:"
            li.append(strong)
            li.append(f" {value}")
        ul.append(li)
    block.append(ul)
    info_list.replace_with(block)


_IELTS_SENTENCE = re.compile(
    r"(equivalent to an overall IELTS score of\s+(\d+(?:\.\d+)?),?\s+with no individual band below\s+(\d+(?:\.\d+)?)\.?)",
    re.I,
)


def cleanup_course_markdown_uni(markdown: str) -> str:
    """Restate Otago's IELTS sentence in the Stage 1 parser shape.

    Pages say "equivalent to an overall IELTS score of 6.0, with no individual
    band below 5.5"; the parser reads "IELTS 6.0 overall with no less than 5.5
    in each band". Append that form once, after the first matching sentence.
    """
    if re.search(r"IELTS\s+[\d.]+\s+overall\s+with\s+no\s+less\s+than", markdown, re.I):
        return markdown
    match = _IELTS_SENTENCE.search(markdown)
    if not match:
        return markdown
    line_end = markdown.find("\n", match.end())
    if line_end == -1:
        line_end = len(markdown)
    addition = f"\n\nIELTS {match.group(2)} overall with no less than {match.group(3)} in each band."
    return markdown[:line_end] + addition + markdown[line_end:]


if __name__ == "__main__":
    raise SystemExit(main())
