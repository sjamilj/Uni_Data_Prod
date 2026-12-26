"""University-specific course markdown cleanup for Middlesex University.

mdx.ac.uk course pages are a flat list of blocks inside ``.js-content-wrapper``.
Each logical section starts at a ``span.js-nav-anchor`` whose text is the
course-nav label (Course overview, Entry requirements, Fees and funding, ...).

``preprocess_course_html_uni`` (called by shared CourseMarkdownBuilder before
COURSE_CLEAN_BLOCKS are selected) rewrites the page so the .env selectors work:

- ``.course-details``           dt/dd strip -> "Label: value" list
- ``#mdx-entry-requirements``   International entry tab only (the tab panes
                                are all in the static HTML, so no click needed)
- ``#mdx-fees-and-funding``     fees blocks without UK students / Fees disclaimers

Simple heading removal stays in code/.env (COURSE_MARKDOWN_REMOVE_SECTIONS).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Tag

_SHARED = Path(__file__).resolve().parents[2] / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from course_markdown_cleanup import main

# Blocks under a nav anchor that are marketing / forms, not course data.
_SKIP_BLOCK_CLASSES = {
    "form",
    "related-courses",
    "intro",
    "video-banner",
    "gallery",
    "accolades",
    "course-rich-content",
}

# section anchor label (lowercase prefix) -> wrapper id.
# "fees" also covers "Fees and funding". Course overview is not extracted.
_SECTION_IDS = (
    ("entry requirements", "mdx-entry-requirements"),
    ("fees", "mdx-fees-and-funding"),
)

# Boilerplate blocks dropped by heading text (lowercase prefix).
_DROP_BLOCK_HEADINGS = ("important information",)

_HEADING_TAGS = ("h2", "h3", "h4")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _group_by_nav_anchor(wrapper: Tag) -> dict[str, list[Tag]]:
    groups: dict[str, list[Tag]] = {}
    current: str | None = None
    for child in wrapper.find_all(recursive=False):
        classes = child.get("class") or []
        if "js-nav-anchor" in classes:
            current = _norm(child.get_text())
            groups.setdefault(current, [])
            continue
        if current is None or not child.get_text(strip=True):
            continue
        if _SKIP_BLOCK_CLASSES.intersection(classes):
            continue
        first = child.find(_HEADING_TAGS)
        if first is not None and _norm(first.get_text()).startswith(_DROP_BLOCK_HEADINGS):
            continue
        groups[current].append(child)
    return groups


def _format_course_details(soup: BeautifulSoup) -> None:
    """Turn the dt/dd details strip into a plain list: 'Start: October 2026'."""
    details = soup.select_one(".course-details")
    if not details:
        return
    items: list[tuple[str, str]] = []
    for item in details.select(".course-details__row__item"):
        dt, dd = item.find("dt"), item.find("dd")
        if not dt or not dd:
            continue
        label = re.sub(r"\s+", " ", dt.get_text(" ", strip=True))
        value = re.sub(r"\s+", " ", dd.get_text(" ", strip=True))
        if label and value:
            items.append((label, value))
    if not items:
        return
    ul = soup.new_tag("ul")
    for label, value in items:
        li = soup.new_tag("li")
        strong = soup.new_tag("strong")
        strong.string = f"{label}:"
        li.append(strong)
        li.append(f" {value}")
        ul.append(li)
    details.clear()
    details.append(ul)


def _keep_international_entry_tab(section: Tag, soup: BeautifulSoup) -> None:
    """Keep only the International entry tab pane; drop UK entry / How to apply."""
    buttons = section.select('.nav-pills [role="tab"]')
    intl_pane: Tag | None = None
    for button in buttons:
        if _norm(button.get_text()).startswith("international"):
            target = (button.get("data-bs-target") or button.get("href") or "").lstrip("#")
            if target:
                intl_pane = section.find(id=target)
            break
    if intl_pane is None:
        return  # no tabs or no International tab: leave the section as-is

    heading = soup.new_tag("h3")
    heading.string = "International entry"
    body = soup.new_tag("div", attrs={"class": "mdx-international-entry"})
    body.append(heading)
    for child in list(intl_pane.contents):
        body.append(child.extract())

    tab_content = intl_pane.find_parent(class_="tab-content")
    nav = section.select_one(".nav-pills")
    if nav is not None:
        nav.decompose()
    if tab_content is not None:
        tab_content.replace_with(body)
    else:
        intl_pane.replace_with(body)


def _remove_heading_section(heading: Tag) -> None:
    """Remove a heading and the siblings after it up to the next same/higher heading."""
    level = int(heading.name[1])
    node = heading.next_sibling
    heading.decompose()
    while node is not None:
        nxt = node.next_sibling
        if isinstance(node, Tag):
            if node.name in _HEADING_TAGS and int(node.name[1]) <= level:
                break
            inner = node.find(_HEADING_TAGS) if node.name not in _HEADING_TAGS else None
            if inner is not None and int(inner.name[1]) <= level:
                break
        node.extract()
        node = nxt


def _drop_uk_fees(section: Tag) -> None:
    # The block heading comes from .env ("Fees and funding"); drop the page's own
    # h2 ("Fees" / "Fees and funding") so it is not repeated.
    own = section.find("h2")
    if own is not None and _norm(own.get_text()).startswith("fees"):
        own.decompose()
    for block in list(section.find_all(recursive=False)):
        first = block.find(_HEADING_TAGS)
        # UK-only policy blocks, e.g. "Changes to tuition fees ... for UK undergraduate students"
        if first is not None and "uk undergraduate" in _norm(first.get_text()):
            block.decompose()
    for heading in list(section.find_all(_HEADING_TAGS)):
        if heading.parent is None:
            continue
        if _norm(heading.get_text()).startswith(("uk students", "fees disclaimer")):
            _remove_heading_section(heading)


def _strip_heading_footnotes(soup: BeautifulSoup) -> None:
    """'International students<sup>2</sup>' -> 'International students'."""
    for sup in soup.select("h2 sup, h3 sup, h4 sup"):
        sup.decompose()


def preprocess_course_html_uni(soup: BeautifulSoup) -> None:
    _format_course_details(soup)
    _strip_heading_footnotes(soup)

    wrapper = soup.select_one(".js-content-wrapper")
    if wrapper is None:
        return
    groups = _group_by_nav_anchor(wrapper)

    for label, blocks in groups.items():
        section_id = next(
            (sid for prefix, sid in _SECTION_IDS if label.startswith(prefix)),
            None,
        )
        if section_id is None or not blocks or soup.find(id=section_id):
            continue
        section = soup.new_tag("section", attrs={"id": section_id})
        blocks[0].insert_before(section)
        for block in blocks:
            section.append(block.extract())
        if section_id == "mdx-entry-requirements":
            _keep_international_entry_tab(section, soup)
        elif section_id == "mdx-fees-and-funding":
            _drop_uk_fees(section)


def cleanup_course_markdown_uni(markdown: str) -> str:
    """Per-university rules after shared .env section removal. Default: no-op."""
    return markdown


if __name__ == "__main__":
    raise SystemExit(main())
