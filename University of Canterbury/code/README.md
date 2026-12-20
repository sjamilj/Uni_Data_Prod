# University of Canterbury (unit-05 / uc): hybrid pipeline (LLM when Ollama is up, rules when not)

No browser needed: canterbury.ac.nz answers plain requests. Needs `requests`, `beautifulsoup4`, `lxml`.

## Run
- Dashboard: select University of Canterbury → **(1) Scrape URLs** (`uc_scrape.py`) → **(6) Execute** (`uc_execute.py`).
- CLI from `code/`: `python uc_scrape.py` then `python uc_execute.py [--llm auto|on|off] [--limit N]`
- Rebuild from saved pages without network: `python uc_scrape.py --from-cache`

Output: `output/dev_courses_University of Canterbury.csv` (shared export name and columns) + `output/UC_needs_review.csv`.

## Where the courses come from
The qualifications listing page builds its list with JavaScript, so `uc_scrape.py` reads the qualifications sitemap
(`en.sitemap.study-academic-study-qualifications-sitemap.xml`, 260 entries) and fetches each page.
Kept (operator scope): bachelor's (incl. honours), master's, professional master's, doctorates.
Removed: Ako Bachelor of Teaching and Learning, certificates, graduate/postgraduate diplomas and certificates,
sub-degree "Diploma in ..." qualifications, `*-specialisations` info pages.
Programmes marked "Not available to international students" are dropped in the build (Doctor of Education, Doctor of Health Sciences).

Scrape also writes the shared inputs (`course_urls.csv`, `*_course_urls.csv`, `course_page_map.csv`, `scrape_progress.json`),
so the shared pipeline reuses the saved pages.

## With or without the LLM
Same as Lincoln: `"no_llm": true` stops the dashboard blocking on Ollama; `uc_execute.py` decides.
- Ollama reachable: `uc_build.py` → `output/UC_rules.csv`, `shared/run_course_pipeline.py --execute --resume --all`, then
  `uc_merge.py` (rule fields win: entry GPA, English, deposit, currency; LLM blanks filled from the page facts).
- Ollama not reachable / `--llm off`: `uc_build.py` writes the dev CSV directly.

## Rules applied
- Study level: bachelor's = undergraduate, except 1-year honours (BA, BCom, BMus, BSc, BPsychSci Hons) = postgraduate;
  4-year honours (BE, Digital Screen, Environmental Science, Social Work, Speech and Language Pathology) = undergraduate.
  Master's = postgraduate, doctorates = postgraduate_research.
- tuitionFee: 2027 international estimate scaled to 120 points (one full-time year). Ranges (PhD) use the upper value.
- initialDeposit: same as the annual international tuition fee.
- courseDuration: full-time duration in months; ranges use the upper value.
- intakeInfo: months named in "Start" with year 27 ("first day of any month" = all 12).
- Entry: UG = HSC, GPA 3.0/4.0. PG = CGPA 2.70–3.00/4.00, minGpa 2.7.
- English: UG IELTS 6.0/5.5, PTE 50/42, TOEFL 4.0/3.0 (new 1–6 scale; old 80/19 in the notes).
  PG IELTS 6.5/6.0, PTE 58/50, TOEFL 4.5/3.5 (old 90/19 in the notes).
- Scholarships: undergraduate rows = Eamon Molloy Memorial Scholarship NZ$10,000 (Ah Nua Scholarship NZ$5,000 also described in scholarshipMetaData). Postgraduate/research: none supplied (blank).
