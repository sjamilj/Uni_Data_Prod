# Lincoln University (unit-07 / lu): hybrid pipeline (LLM when Ollama is up, rules when not)

Needs Python 3, `beautifulsoup4`, `lxml`, `playwright` (already used by `shared/`).

## Why a browser is needed
lincoln.ac.nz is behind Cloudflare (plain requests get 403), and the Programme Search pager is JavaScript-only.
`lu_scrape.py` attaches to **your own** Chrome/Edge over CDP (`shared/browser_device_profile.py`) and clicks through.

1. Close Brave, then start it with remote debugging (cmd):
   ```cmd
   taskkill /F /IM brave.exe
   "C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe" --remote-debugging-port=9222 --user-data-dir="%LOCALAPPDATA%\BraveSoftware\Brave-CDP"
   ```
   (Chrome/Edge work the same way with their own exe path.)
2. Open https://www.lincoln.ac.nz/ in that window and complete any verification yourself.
3. Run Scrape (dashboard step 1), or: `python lu_scrape.py`
4. Run Execute (dashboard step 6), or: `python lu_execute.py [--llm auto|on|off] [--limit N]`

Output: `output/dev_courses_Lincoln University.csv` (same name and columns as the shared export), plus `output/LU_needs_review.csv`.
Programme pages are saved in `output/course_pages/`, so a stopped scrape resumes where it left off.

## With or without the LLM
The dashboard never blocks on Ollama for Lincoln (`"no_llm": true` in `pipeline_override.json`); `lu_execute.py` decides:
- **Ollama reachable** (host from `dashboard/pipeline_config.json`): `lu_build.py` → `output/LU_rules.csv`, then
  `shared/run_course_pipeline.py --execute --resume --all` (clean → LLM → normalize → export; download is skipped because
  `lu_scrape.py` already saved every page and marked it in `scrape_progress.json` / `course_page_map.csv`), then `lu_merge.py`:
  rule fields (entry GPA, English, scholarship, deposit, currency) always win; other blanks are filled from the page quick facts;
  courses the LLM missed are added. Raw LLM export is kept as `output/LU_llm_export.csv`.
- **Ollama not reachable** (or `--llm off`): `lu_build.py` writes the dev CSV directly.
- If the shared step fails entirely, the rules build is used.

`lu_scrape.py` uses `LU_CDP_URL` (not `COURSE_DOWNLOAD_CDP_URL`) so the shared download stays headless and never needs your browser.
Offline parser check (no browser): `python lu_scrape.py --offline`.

## Files
- `lu_parse.py`: listing rows and programme-page quick facts (start dates, qualification, duration, credits, fee estimate, entry requirements)
- `lu_scrape.py`: listing (filter `term6` = Bachelors, Graduate Diplomas, Honours, PhD, Postgraduate Diplomas, Research Master's, Taught and Research Master's, Taught Master's; Study Abroad left out) → `Lincoln_University_courses.csv`
- `lu_build.py`: shared dev columns (`DEV_COURSE_CSV_COLUMNS` from `shared/export_dev_courses.py`). University-wide rules are the blocks at the top of the file
- `lu_merge.py`: LLM export + rules build
- `lu_execute.py`: picks LLM or rules mode
- `LU_programme_map.csv`: title keyword → programmeName, then subject-area tag → programmeName (first match wins)

## Rules applied
- tuitionFee: the international fee estimate scaled to 120 credits (one full-time year). Example: NZ$66,000 for 180 credits → 44,000
- initialDeposit: same as the annual international tuition fee
- courseDuration: years on the page → months. PhD with no duration → 36 (rule; listed in the review file)
- intakeInfo: upcoming start dates, e.g. `Feb-27, Jul-27`
- Entry: UG = HSC, GPA 3.5/5.0. PG taught = B average, minGpa 3.0 (CGPA 2.75–3.0 / 4.0). Research master's, Honours, PhD = B+, minGpa 3.3
- English: UG IELTS 6.0/5.5, PTE 50/42, TOEFL 60 (Writing 18). PG IELTS 6.5/6.0, PTE 58/50, TOEFL 80 (lowest section 18). TOEFL is on the 120 scale
- Scholarships: Bachelors → International Undergraduate Scholarship NZ$3,000 (Vice-Chancellor's NZ$5,000 noted). Taught master's on the B list → Taught Master Merit Scholarship NZ$10,000 (NZ$15,000 for A average noted where it applies). Others: none

## Still blank
higherDegreeName, higherGpa, PG minDegreeName, applicationFee, commission, applicationDeadline.
