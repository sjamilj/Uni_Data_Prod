"""VUW Execute (no LLM): step1_build_prod.py, then step2_programme_and_scholarship.py.

Run:  python vuw_execute.py [--code-dir <uni>/code]
Input:  <uni>/VUW_courses_with_fees.csv (from vuw_scrape_fees.py)
Output: <uni>/output/dev_courses_Victoria_University_of_Wellington.csv
"""
import argparse, os, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument("--code-dir", default=os.path.dirname(os.path.abspath(__file__)))
CODE = os.path.abspath(ap.parse_args().code_dir)
UNI = os.path.dirname(CODE)
OUT = os.path.join(UNI, "output")
SRC = os.path.join(UNI, "VUW_courses_with_fees.csv")
UPD = os.path.join(OUT, "Victoria_University_of_Wellington_updated.csv")
FINAL = os.path.join(OUT, "dev_courses_Victoria_University_of_Wellington.csv")

if not os.path.isfile(SRC):
    sys.exit(f"Missing {SRC}. Run Scrape (vuw_scrape_fees.py) first.")
os.makedirs(OUT, exist_ok=True)

steps = [
    ["step1_build_prod.py", SRC, UPD],
    ["step2_programme_and_scholarship.py", SRC, UPD,
     os.path.join(CODE, "VUW_programme_mapped.csv"), os.path.join(CODE, "VUW_programme_new_needed.csv"), FINAL],
]
for script, *args in steps:
    print(f"=== {script} ===", flush=True)
    rc = subprocess.call([sys.executable, "-u", os.path.join(CODE, script), *args])
    if rc:
        sys.exit(f"{script} failed (exit {rc})")
print("Done:", FINAL)
