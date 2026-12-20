"""Canterbury Execute: shared LLM pipeline when Ollama is up, rules-only build when it is not.

Run:  python uc_execute.py [--code-dir <uni>/code] [--llm auto|on|off] [--limit N]
Input:  <uni>/University_of_Canterbury_courses.csv and output/ shared inputs (both from uc_scrape.py)
Output: <uni>/output/dev_courses_University of Canterbury.csv   (+ output/UC_needs_review.csv)

LLM mode:   uc_build.py -> output/UC_rules.csv
            shared/run_course_pipeline.py --execute (clean -> LLM -> normalize -> export; pages already saved)
            uc_merge.py: rule fields win, LLM blanks filled from the page quick facts
Rules mode: uc_build.py writes the dev CSV directly.
"""
import argparse, csv, json, os, shutil, subprocess, sys, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--code-dir", default=os.path.dirname(os.path.abspath(__file__)))
ap.add_argument("--llm", choices=["auto", "on", "off"], default=os.environ.get("UC_LLM", "auto"))
ap.add_argument("--limit", type=int, default=0, help="LLM mode: only N courses (smoke test)")
a = ap.parse_args()
CODE = os.path.abspath(a.code_dir)
UNI = os.path.dirname(CODE)
REPO = os.path.dirname(UNI)
OUT = os.path.join(UNI, "output")
SRC = os.path.join(UNI, "University_of_Canterbury_courses.csv")
FINAL = os.path.join(OUT, "dev_courses_University of Canterbury.csv")
RULES = os.path.join(OUT, "UC_rules.csv")
REVIEW = os.path.join(OUT, "UC_needs_review.csv")
PY = sys.executable


def run(*cmd):
    print(">", " ".join(os.path.basename(c) if c.endswith(".py") else c for c in cmd), flush=True)
    return subprocess.call([PY, "-u", *cmd])


def ollama_host():
    try:
        cfg = json.load(open(os.path.join(REPO, "dashboard", "pipeline_config.json"), encoding="utf-8"))
        return (cfg.get("ollama_host") or "http://localhost:11434").rstrip("/")
    except (OSError, ValueError):
        return "http://localhost:11434"


def ollama_ok(host):
    try:
        with urllib.request.urlopen(host + "/api/tags", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


if not os.path.isfile(SRC):
    sys.exit(f"Missing {SRC}. Run Scrape (uc_scrape.py) first.")
os.makedirs(OUT, exist_ok=True)
MAP = os.path.join(CODE, "UC_programme_map.csv")
host = ollama_host()
use_llm = a.llm == "on" or (a.llm == "auto" and ollama_ok(host))
if a.llm == "on" and not ollama_ok(host):
    sys.exit(f"--llm on but Ollama is not reachable at {host}.")

if not use_llm:
    print(f"=== RULES MODE (no LLM; Ollama {'skipped' if a.llm == 'off' else 'not reachable at ' + host}) ===")
    sys.exit(run(os.path.join(CODE, "uc_build.py"), SRC, MAP, FINAL, REVIEW) or print("Done:", FINAL))

print(f"=== LLM MODE (Ollama at {host}) ===")
if run(os.path.join(CODE, "uc_build.py"), SRC, MAP, RULES, REVIEW):
    sys.exit("uc_build.py failed")
levels = []
for lv in ("undergraduate", "postgraduate", "postgraduate_research"):
    p = os.path.join(OUT, f"{lv}_course_urls.csv")
    if os.path.isfile(p) and len(list(csv.reader(open(p, encoding="utf-8-sig")))) > 1:
        levels += ["--study-level", lv]
cmd = [os.path.join(REPO, "shared", "run_course_pipeline.py"), "--code-dir", CODE, "--execute", "--resume",
       "--host", host, *levels, *(["--limit", str(a.limit)] if a.limit else ["--all"])]
if os.path.isfile(FINAL):
    os.remove(FINAL)  # so a stale file cannot hide a failed export
rc = run(*cmd)
if not os.path.isfile(FINAL):
    print(f"Shared export missing (exit {rc}); falling back to the rules build.")
    shutil.copyfile(RULES, FINAL)
    sys.exit(0)
if rc:
    print(f"Note: shared pipeline exited {rc} (some courses failed); merging what was extracted.")
LLMRAW = os.path.join(OUT, "UC_llm_export.csv")
shutil.copyfile(FINAL, LLMRAW)
sys.exit(run(os.path.join(CODE, "uc_merge.py"), LLMRAW, RULES, FINAL) or print("Done:", FINAL))
