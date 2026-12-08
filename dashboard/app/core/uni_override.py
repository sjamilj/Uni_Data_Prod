"""Per-university phase override: {Uni}/code/pipeline_override.json.

Example:
    {"scrape_urls": ["code/my_scraper.py"], "execute": ["code/my_execute.py"], "no_llm": true}

Script paths are relative to the university folder. Each script gets --code-dir <code_dir>.
Phases not listed use the shared scripts as usual.
"""

from __future__ import annotations

import json
from pathlib import Path

OVERRIDE_FILE = "pipeline_override.json"


def load_override(code_dir: Path) -> dict | None:
    path = Path(code_dir) / OVERRIDE_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def override_script(code_dir: Path, phase_id: str) -> Path | None:
    data = load_override(code_dir) or {}
    scripts = data.get(phase_id)
    if not scripts:
        return None
    first = scripts[0] if isinstance(scripts, list) else scripts
    return Path(code_dir).parent / str(first)


def is_no_llm(code_dir: Path) -> bool:
    return bool((load_override(code_dir) or {}).get("no_llm"))
