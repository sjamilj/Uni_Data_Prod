#!/usr/bin/env python3
"""Backfill University of Otago normalized course fields from saved clean markdown.

Deterministic and offline: never calls an LLM or downloads pages.

- Fills blank tuitionFee/currency, courseDuration and intakeInfo from the
  ``## Key facts`` block that code/course_markdown_cleanup.py builds (tuition
  falls back to the Fees tab "International ... / ### NZ $..." pair).
- Fills blank degreeName with the award abbreviation in the course title,
  e.g. "Bachelor of Commerce (BCom)" -> "BCom".
- Otago's initial deposit is the first-year tuition fee
  (output/clean/uni/deposit.md), so initialDeposit is set to tuitionFee.
  When a course has no published tuition fee, any LLM-produced deposit is
  cleared rather than kept as an ungrounded number.
- Rebuilds the "English Requirement" block and IELTS/TOEFL/PTE scores: the
  course page's own IELTS sentence wins; TOEFL/PTE come from the matching row
  of clean/uni/english-requirements.md (programme-specific row if the course
  is BSW, MSCW, LLM or Clinical Dentistry, otherwise the study-level row).
- Rebuilds scholarshipAmount/Type/MetaData from clean/uni/scholarships.md for
  the scholarship the LLM chose.

Run from the repository root after academic normalization:
    python shared/normalize_admission_data.py "University of Otago"
    python "University of Otago/code/backfill_normalized.py"
    python shared/export_dev_courses.py --code-dir "University of Otago/code"
"""

from __future__ import annotations

import json
import re
from pathlib import Path

UNIVERSITY_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = UNIVERSITY_DIR / "output"
EXTRACTED_DIR = OUTPUT_DIR / "extracted"
CLEAN_DIR = OUTPUT_DIR / "clean"

FEE_RE = re.compile(r"(?im)^\s*-\s*International students:\s*NZ\s*\$\s*([\d,]+)")
FEES_TAB_RE = re.compile(r"(?m)^International\b[^\n]*\n+###\s*NZ\s*\$\s*([\d,]+)")
DURATION_RE = re.compile(r"(?im)^\s*-\s*\*\*Duration:\*\*\s*([^\n]+)")
INTAKE_RE = re.compile(r"(?im)^\s*-\s*\*\*Start date:\*\*\s*([^\n]+)")


def _clean_markdown_path(normalized_path: Path) -> Path | None:
    relative = normalized_path.parent.relative_to(EXTRACTED_DIR)
    if relative.parts and relative.parts[0] == "pre_setup_course_extracted":
        level = relative.parts[1] if len(relative.parts) > 1 else ""
        slug = relative.parts[2] if len(relative.parts) > 2 else ""
        candidates = [CLEAN_DIR / "pre_setup_course" / level / f"{slug}.md"]
    else:
        level = relative.parts[0] if relative.parts else ""
        slug = relative.parts[1] if len(relative.parts) > 1 else ""
        candidates = [
            CLEAN_DIR / "courses" / level / f"{slug}.md",
            CLEAN_DIR / "pre_setup_course" / level / f"{slug}.md",
        ]
    return next((path for path in candidates if path.is_file()), None)


UNI_DIR = CLEAN_DIR / "uni"
LEVEL_NAMES = {
    "foundation": "Foundation",
    "undergraduate": "Undergraduate",
    "postgraduate": "Postgraduate",
    "postgraduate_research": "Postgraduate Research",
}
# Programme-specific English rows in english-requirements.md, keyed by URL slug.
SPECIFIC_ENGLISH_ROWS = {
    "bachelor-of-social-work": "Bachelor of Social Work (BSW)",
    "bachelor-of-social-work-with-honours": "Bachelor of Social Work (BSW)",
    "master-of-social-and-community-work-applied": "Master of Social and Community Work (Applied) (MSCW(Applied))",
    "master-of-laws": "Law (LLM, PhD)",
    "doctor-of-clinical-dentistry": "Clinical Dentistry (DClinDent, MComDent, MDent, MOH and PGDip programmes)",
    "master-of-community-dentistry": "Clinical Dentistry (DClinDent, MComDent, MDent, MOH and PGDip programmes)",
    "master-of-dentistry": "Clinical Dentistry (DClinDent, MComDent, MDent, MOH and PGDip programmes)",
    "master-of-oral-health": "Clinical Dentistry (DClinDent, MComDent, MDent, MOH and PGDip programmes)",
}
ENGLISH_FIELDS = (
    "ieltsMinOverall", "ieltsMinSection",
    "toeflMinOverall", "toeflMinSection",
    "pteMinOverall", "pteMinSection",
)
PAGE_IELTS_RE = re.compile(
    r"IELTS score of\s+(\d+(?:\.\d+)?),?\s+with no individual band below\s+(\d+(?:\.\d+)?)", re.I
)
_UNI_CACHE: dict[str, object] = {}


def _uni_json(stem: str):
    """Parse the fenced JSON block of output/clean/uni/{stem}.md (cached)."""
    if stem not in _UNI_CACHE:
        text = (UNI_DIR / f"{stem}.md").read_text(encoding="utf-8")
        block = re.search(r"```json\s*(.*?)```", text, re.S)
        _UNI_CACHE[stem] = json.loads(block.group(1)) if block else []
    return _UNI_CACHE[stem]


def _english_row(level: str, slug: str) -> dict | None:
    rows = _uni_json("english-requirements")
    wanted = SPECIFIC_ENGLISH_ROWS.get(slug.removeprefix("qualifications-"))
    if wanted:
        for row in rows:
            if row.get("ProgramName") == wanted:
                return row
    level_name = LEVEL_NAMES.get(level, "")
    return next((row for row in rows if row.get("TestStudyLevel") == level_name), None)


def _page_english_sentences(markdown: str) -> list[str]:
    """Course-page IELTS sentences (not the parser-shape line cleanup adds)."""
    found: list[str] = []
    for line in markdown.splitlines():
        line = line.strip().lstrip("-* ").strip()
        if PAGE_IELTS_RE.search(line) and line not in found:
            found.append(line)
    return found


def _fix_english(record: dict, level: str, slug: str, markdown: str) -> list[str]:
    row = _english_row(level, slug)
    if not row:
        return []
    values = {field: "" for field in ENGLISH_FIELDS}
    for test in row.get("TestRequirements") or []:
        for field in ENGLISH_FIELDS:
            if test.get(field):
                values[field] = str(test[field])
    description = [str(line) for line in row.get("description") or []]

    page = _page_english_sentences(markdown)
    if page:
        # The course page states the IELTS requirement for this programme: it wins.
        match = PAGE_IELTS_RE.search(page[0])
        values["ieltsMinOverall"], values["ieltsMinSection"] = match.group(1), match.group(2)
        description = page + [line for line in description if not line.lower().startswith("ielts")]

    changed: list[str] = []
    for field, value in values.items():
        if str(record.get(field) or "") != value:
            record[field] = value
            changed.append(field)

    blocks = record.get("AcademicRequirementsMetaData") or []
    if isinstance(blocks, dict):
        blocks = [blocks]
    english = {"subtitle": "English Requirement", "description": description}
    others = [b for b in blocks if not (isinstance(b, dict) and b.get("subtitle") == "English Requirement")]
    new_blocks = others + [english]
    if new_blocks != blocks:
        record["AcademicRequirementsMetaData"] = new_blocks
        changed.append("AcademicRequirementsMetaData")
    return changed


def _fix_scholarship(record: dict, level: str) -> list[str]:
    """Rebuild amount/metadata from scholarships.md for the LLM-chosen scholarship."""
    name = str(record.get("scholarshipName") or "").strip()
    level_name = LEVEL_NAMES.get(level, "")
    at_level = [r for r in _uni_json("scholarships") if r.get("scholarshipStudyLevel") == level_name]
    # Keep the LLM's choice only when that scholarship is offered at this study
    # level; otherwise use the first scholarship listed for the level.
    row = next((r for r in at_level if r.get("scholarshipName") == name), at_level[0] if at_level else None)
    if not row:
        return []
    meta = [{
        "subtitle": "Scholarships",
        "description": [row.get("Eligibility", ""), *row.get("description", [])],
    }]
    changed: list[str] = []
    for field, value in (
        ("scholarshipName", row.get("scholarshipName", "")),
        ("scholarshipAmount", row.get("Amount", "")),
        ("scholarshipType", row.get("scholarshipType", "")),
        ("scholarshipMetaData", meta),
    ):
        if record.get(field) != value:
            record[field] = value
            changed.append(field)
    return changed


_ABBREV_RE = re.compile(r"^[A-Z][A-Za-z]*(?: [A-Z][A-Za-z]*)?(?:\([A-Za-z]+\))?$")
_QUALIFIER_WORDS = {"coursework", "thesis", "applied"}


def _paren_groups(text: str) -> list[str]:
    """Top-level balanced (...) groups: 'MA (Coursework) (MA(Coursework))' -> ['Coursework', 'MA(Coursework)']."""
    groups: list[str] = []
    depth, start = 0, 0
    for i, ch in enumerate(text):
        if ch == "(":
            if depth == 0:
                start = i + 1
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
            if depth == 0:
                groups.append(text[start:i].strip())
    return groups


def _degree_abbreviation(course_name: str) -> str:
    """Otago titles carry the award abbreviation: 'Bachelor of Commerce (BCom)' -> 'BCom'."""
    for group in reversed(_paren_groups(course_name)):
        if group.casefold() in _QUALIFIER_WORDS:
            continue
        if _ABBREV_RE.match(group):
            return group
    return ""


def slug_from_path(path: Path) -> str:
    """extracted/{level}/qualifications-{slug}/normalized.json -> {slug}."""
    return re.sub(r"^(?:study-)?qualifications-", "", path.parent.name)


def _csv_abbreviations() -> dict[str, str]:
    """Clean abbreviations from Otago_courses.csv keyed by URL slug (fallback only)."""
    if "csv" not in _UNI_CACHE:
        import csv

        table: dict[str, str] = {}
        source = UNIVERSITY_DIR / "Otago_courses.csv"
        if source.is_file():
            with source.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    abbrev = (row.get("abbreviation") or "").strip()
                    slug = (row.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
                    if slug and _ABBREV_RE.match(abbrev):
                        table[slug] = abbrev
        _UNI_CACHE["csv"] = table
    return _UNI_CACHE["csv"]  # type: ignore[return-value]


def _key_facts(markdown: str) -> str:
    match = re.search(r"(?ims)^##\s+Key facts\s*$\n(.*?)(?=^##\s+|\Z)", markdown)
    return match.group(1) if match else ""


def _apply(path: Path) -> list[str]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"SKIP {path.relative_to(OUTPUT_DIR)}: {exc}")
        return []
    if not isinstance(record, dict):
        return []

    md_path = _clean_markdown_path(path)
    markdown = md_path.read_text(encoding="utf-8") if md_path else ""
    facts = _key_facts(markdown)
    found: dict[str, str] = {}
    if fee := FEE_RE.search(facts):
        found["tuitionFee"] = fee.group(1).replace(",", "")
        found["currency"] = "NZD"
    elif fee := FEES_TAB_RE.search(markdown):
        # Some pages show the international fee only in the Fees tab:
        # "International 2027 (120 / 180 pts)" then "### NZ $46,300 - $74,760".
        found["tuitionFee"] = fee.group(1).replace(",", "")
        found["currency"] = "NZD"
    if duration := DURATION_RE.search(facts):
        found["courseDuration"] = duration.group(1).strip()
    if intake := INTAKE_RE.search(facts):
        found["intakeInfo"] = intake.group(1).strip()

    degree = _degree_abbreviation(str(record.get("courseName") or ""))
    if not degree:
        degree = _csv_abbreviations().get(slug_from_path(path), "")
    if degree:
        found["degreeName"] = degree

    changed: list[str] = []
    for key, value in found.items():
        if value and not str(record.get(key) or "").strip():
            record[key] = value
            changed.append(key)

    tuition = str(record.get("tuitionFee") or "").strip()
    if str(record.get("initialDeposit") or "").strip() != tuition:
        record["initialDeposit"] = tuition
        changed.append("initialDeposit")

    parts = path.parent.relative_to(EXTRACTED_DIR).parts
    if parts and parts[0] == "pre_setup_course_extracted":
        parts = parts[1:]
    level, slug = (parts[0], parts[1]) if len(parts) >= 2 else ("", "")
    changed += _fix_english(record, level, slug, markdown)
    changed += _fix_scholarship(record, level)

    if changed:
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def main() -> int:
    if not EXTRACTED_DIR.is_dir():
        raise SystemExit(f"No extracted directory found: {EXTRACTED_DIR}")
    paths = sorted(EXTRACTED_DIR.rglob("normalized.json"))
    updated = 0
    for path in paths:
        changed = _apply(path)
        if changed:
            updated += 1
            print(f"Updated {path.relative_to(OUTPUT_DIR)}: {', '.join(changed)}")
    print(f"Updated {updated} / {len(paths)} normalized.json files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
