# VUW: from VUW_courses_with_fees.csv to the final CSV

Needs Python 3 only (no extra packages).

## Check out this codebase (VUW + shared + dashboard)
Selecting VUW in the dashboard does this automatically (commit pinned in UNIVERSITIES_REGISTRY.md). By hand, from the repo root:
```powershell
.\scripts\checkout-uni.cmd -Pick vuw -Commit b5b0824 -IncludeShared
```
If your current branch has the old checkout-uni script (it does not restore dashboard/), also run:
```powershell
git restore --source b5b0824 -- dashboard
```

## Run from the dashboard (no LLM)
`pipeline_override.json` makes the dashboard use VUW's own scripts:
- (1) Scrape URLs -> `vuw_scrape_fees.py` (resumable; writes `VUW_courses_with_fees.csv` in the uni folder)
- (6) Execute -> `vuw_execute.py` (step 1 then step 2; Ollama not needed)
- Output: `output/dev_courses_Victoria_University_of_Wellington.csv`

CLI equivalent: `python vuw_execute.py --code-dir .`

## Run the steps by hand
```
python3 step1_build_prod.py VUW_courses_with_fees.csv Victoria_University_of_Wellington_updated.csv

python3 step2_programme_and_scholarship.py VUW_courses_with_fees.csv Victoria_University_of_Wellington_updated.csv VUW_programme_mapped.csv VUW_programme_new_needed.csv Victoria_University_of_Wellington_final.csv
```

## What each step does
Step 1 (30 project columns)
- programmeName: subject, with "Postgraduate " removed
- degreeName: abbreviation, "(Hons)" removed (BE -> BEng, MFA(CP) -> MFA, MBmedSc -> MBiomedSci)
- courseName: "<qualification> in <subject>", for example "Bachelor of Arts in Music"
- courseKey: victoria_university_of_wellington__<degree>__<course name>__standard
- courseDuration: years to months. Doctorates with 360 points and no duration get 36 (rule, not from the page)
- tuitionFee: per year in NZD. "Full programme" fees are divided by the years
- feesMetaData: JSON with the fee text, the Student Services Fee and an Initial Deposit line
- initialDeposit: the annual tuition fee
- AcademicRequirementsMetaData: two parts, "Entry Requirements" and "English Requirement" (one line per accepted test, the "Check our English requirements page" line is dropped)
- minDegreeName / minGpa: HSC and its GPA, undergraduate only
- IELTS / TOEFL / PTE: read from the English text (TOEFL stays on the old 120 scale)
- courseUrlExternal: qualificationUrl
- Rows with no qualification name are skipped (rows 162, 163, 604 in the source)

Step 2
- Replaces programmeName using the two mapping files (subject -> programme)
- Fills scholarships:
  - Undergraduate Bachelor: VUW Undergraduate International Scholarship, 15000
  - Postgraduate Master's: VUW Postgraduate International Scholarship, 10000
  - Postgraduate Honours (Bachelor of ... with Honours): Wellington Graduate Award, 5000
  - Doctoral: none

## Change something
- Programme mapping: edit VUW_programme_mapped.csv or VUW_programme_new_needed.csv (third column), then run step 2 again.
- Scholarship text or amounts: edit the UG, PG, HON blocks at the top of step 2.
- Degree names not in your list (BCom, BPols, MHlth, DMA and others): add a mapping to the ALI dictionary in step 1.

## Still blank in the final file
higherDegreeName, higherGpa, postgraduate minDegreeName/minGpa, applicationFee, commission, applicationDeadline, intakeInfo (139 rows), and the doctoral scholarships.
