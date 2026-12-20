"""University of Canterbury scrape (no LLM, no browser): qualifications sitemap -> qualification pages.

Run:  python uc_scrape.py [--code-dir <uni>/code] [--from-cache]
Writes:
  <uni>/University_of_Canterbury_courses.csv     quick facts per qualification (input to uc_build.py)
  <uni>/output/course_pages/*.html                saved pages (resumable; delete a file to refetch)
  <uni>/output/course_urls.csv, *_course_urls.csv, course_page_map.csv, scrape_progress.json  (shared inputs)
The qualifications listing page builds its list with JavaScript, so the sitemap is the source.
"""
import argparse, csv, json, sys, time
from pathlib import Path

import requests

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(CODE.parents[1]))
sys.path.insert(0, str(CODE.parents[1] / "shared"))  # shared modules import each other by bare name
from uc_parse import SITEMAP, sitemap_urls, keep_url, parse_qualification, study_level  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--code-dir", default=str(CODE))
ap.add_argument("--from-cache", action="store_true", help="no network: rebuild from saved pages")
args = ap.parse_args()
UNI = Path(args.code_dir).resolve().parent
OUTDIR = UNI / "output"
CACHE = OUTDIR / "course_pages"
CACHE.mkdir(parents=True, exist_ok=True)
OUTCSV = UNI / "University_of_Canterbury_courses.csv"
URLLIST = UNI / "University_of_Canterbury_sitemap_urls.csv"
COLS = ["url", "title", "studyLevel", "start", "points", "duration", "feeYear", "internationalFee", "internationalFeeRange", "feePoints", "intlNotAvailable", "entryText"]
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "en-NZ,en;q=0.9"}
sess = requests.Session()


def slug(url):
    return url.rstrip("/").rsplit("/", 1)[-1]


def get(url):
    for attempt in range(3):
        try:
            r = sess.get(url, headers=H, timeout=60)
            if r.status_code == 200:
                return r.text
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(3 * (attempt + 1))
    return None


def write_shared_inputs(rows):
    from shared.scrape_course_urls import ArtifactStore, PROGRESS_FILE
    from shared.study_level import UrlLevelMap, write_level_csvs
    urls = sorted(r["url"] for r in rows)
    levels = UrlLevelMap()
    for r in rows:
        levels.add(r["url"], r["studyLevel"], "qualifications-sitemap")
    saved = [[r["url"], f"course_pages/{slug(r['url'])}.html"] for r in rows]
    store = ArtifactStore(OUTDIR)
    store.write_course_urls(urls)
    write_level_csvs(OUTDIR, levels)
    store.write_page_map(saved)
    pf = OUTDIR / PROGRESS_FILE
    prog = json.loads(pf.read_text(encoding="utf-8")) if pf.is_file() else {}
    prog.update(course_urls=urls, url_levels=levels.to_progress(), phase="download_complete",
                downloaded_urls=sorted(set(prog.get("downloaded_urls", [])) | set(urls)))
    prog.setdefault("failed_urls", [])
    pf.write_text(json.dumps(prog, indent=2), encoding="utf-8")
    print(f"Shared inputs: {len(urls)} URLs -> {OUTDIR}")


def main():
    if args.from_cache:
        urls = [r["url"] for r in csv.DictReader(open(URLLIST, encoding="utf-8-sig"))]
    else:
        xml = get(SITEMAP)
        if not xml:
            sys.exit("Could not fetch the qualifications sitemap: " + SITEMAP)
        urls = sitemap_urls(xml)
        with open(URLLIST, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f); w.writerow(["url", "kept"]); w.writerows([u, int(keep_url(u))] for u in urls)
    kept = [u for u in urls if keep_url(u)]
    print(f"Sitemap: {len(urls)} qualifications, {len(kept)} kept", flush=True)
    rows, failed = [], []
    for i, u in enumerate(kept, 1):
        f = CACHE / f"{slug(u)}.html"
        if not f.is_file():
            if args.from_cache:
                failed.append(u); continue
            print(f"  [{i}/{len(kept)}] {slug(u)}", flush=True)
            html = get(u)
            if not html:
                failed.append(u); continue
            f.write_text(html, encoding="utf-8")
            time.sleep(1.0)
        p = parse_qualification(f.read_text(encoding="utf-8"))
        p["url"] = u
        p["studyLevel"] = study_level(p["title"], p["duration"])
        rows.append(p)
    with open(OUTCSV, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    write_shared_inputs(rows)
    print(f"Wrote {OUTCSV} ({len(rows)} rows; {len(failed)} failed: {failed[:5]})")


main()
