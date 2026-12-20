"""Lincoln University scrape (no LLM): listing pages -> programme pages -> Lincoln_University_courses.csv

lincoln.ac.nz is behind Cloudflare, so this attaches to YOUR browser over CDP
(shared/browser_device_profile.py). Before running:
  1. Start Chrome/Edge with:  --remote-debugging-port=9222
  2. Open https://www.lincoln.ac.nz/ in it and pass any verification yourself.
  3. Run:  python lu_scrape.py            (or from the dashboard: Scrape URLs)

Resumable: programme pages are saved in <uni>/output/course_pages/ (the shared pipeline's folder). Delete a file to refetch it.
Also writes the shared inputs: output/course_urls.csv, *_course_urls.csv, course_page_map.csv, scrape_progress.json.
Offline check (no browser):  python lu_scrape.py --offline   (parses only the cache + saved samples)
"""
import argparse, csv, os, re, sys, time
from pathlib import Path

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(CODE.parents[1]))
sys.path.insert(0, str(CODE.parents[1] / "shared"))  # shared modules import each other by bare name
from lu_parse import parse_listing, parse_programme, listing_total, study_level, keep  # noqa: E402
import json  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--code-dir", default=str(CODE))
ap.add_argument("--offline", action="store_true")
ap.add_argument("--from-listing", action="store_true", help="rebuild outputs from Lincoln_University_listing.csv + saved pages (no browser)")
ap.add_argument("--cdp-url", default="")
args = ap.parse_args()
UNI = Path(args.code_dir).resolve().parent
OUTDIR = UNI / "output"
CACHE = OUTDIR / "course_pages"
CACHE.mkdir(parents=True, exist_ok=True)
LISTCSV = UNI / "Lincoln_University_listing.csv"
OUTCSV = UNI / "Lincoln_University_courses.csv"

# Qualification types from the Programme Search filter (term6). Study Abroad (100) is left out.
LISTING_URL = ("https://www.lincoln.ac.nz/study/study-programmes/programme-search/"
               "?term6=90%2C94%2C95%2C96%2C98%2C99%2C101%2C102")
COLS = ["url", "title", "subjects", "qualificationType", "qualification", "duration", "credits", "location",
        "startDates", "feeYear", "internationalFee", "internationalFeeCredits", "domesticFee", "entryText"]


def env(key):
    f = CODE / ".env"
    if f.is_file():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip()
    return ""


def slug(url):
    return url.rstrip("/").rsplit("/", 1)[-1]


def write(path, rows, cols):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def crawl_listing(page):
    from shared.browser_device_profile import wait_for_cloudflare_clear
    page.goto(LISTING_URL, wait_until="domcontentloaded", timeout=90000)
    wait_for_cloudflare_clear(page, max_seconds=180)
    page.wait_for_selector("li a[href*='/programme-search/'] h2", timeout=60000)
    rows, seen, n = [], set(), 0
    total = listing_total(page.content())
    while True:
        n += 1
        got = parse_listing(page.content())
        new = [r for r in got if r["url"] not in seen]
        seen.update(r["url"] for r in new)
        rows += new
        print(f"  listing page {n}: {len(got)} rows ({len(rows)}/{total})", flush=True)
        nxt = page.locator("a[title='View next page of results']")
        if not nxt.count() or not new:
            break
        first = got[0]["url"]
        nxt.first.click()
        page.wait_for_function(
            "u => { const a=document.querySelector(\"li a[href*='/programme-search/'] h2\");"
            " return a && a.closest('a').href.split('?')[0] !== u; }", arg=first, timeout=30000)
        page.wait_for_timeout(800)
    if total and len(rows) != total:
        print(f"WARNING: collected {len(rows)} but the site reports {total}")
    return rows


def write_shared_inputs(listing):
    """Inputs for shared/run_course_pipeline.py (download is skipped: pages are already saved)."""
    from shared.scrape_course_urls import ArtifactStore, PROGRESS_FILE
    from shared.study_level import UrlLevelMap, write_level_csvs
    listing = [r for r in listing if keep(r["qualificationType"])]
    urls = sorted({r["url"] for r in listing})
    levels = UrlLevelMap()
    saved = []
    for r in listing:
        levels.add(r["url"], study_level(r["qualificationType"], r["title"]), "programme-search")
        if (CACHE / f"{slug(r['url'])}.html").is_file():
            saved.append([r["url"], f"course_pages/{slug(r['url'])}.html"])
    store = ArtifactStore(OUTDIR)
    store.write_course_urls(urls)
    write_level_csvs(OUTDIR, levels)
    store.write_page_map(saved)
    pf = OUTDIR / PROGRESS_FILE
    prog = json.loads(pf.read_text(encoding="utf-8")) if pf.is_file() else {}
    prog["course_urls"] = urls
    prog["url_levels"] = levels.to_progress()
    prog["downloaded_urls"] = sorted(set(prog.get("downloaded_urls", [])) | {u for u, _ in saved})
    prog.setdefault("failed_urls", [])
    prog["phase"] = "download_complete" if len(saved) == len(urls) else "urls_complete"
    pf.write_text(json.dumps(prog, indent=2), encoding="utf-8")
    print(f"Shared inputs: {len(urls)} URLs, {len(saved)} saved pages -> {OUTDIR}")


def main():
    listing = []
    if args.from_listing:
        listing = list(csv.DictReader(open(LISTCSV, encoding="utf-8-sig", newline="")))
    elif args.offline:
        listing = parse_listing((UNI / "course_listing" / "Programme Search __ Lincoln University.html")
                                .read_text(encoding="utf-8"))
    else:
        from playwright.sync_api import sync_playwright
        from shared.browser_device_profile import try_connect_cdp, cdp_endpoint, wait_for_cloudflare_clear
        cdp = args.cdp_url or env("LU_CDP_URL") or "http://127.0.0.1:9222"
        with sync_playwright() as pw:
            conn = try_connect_cdp(pw, cdp)
            if not conn:
                sys.exit(f"Could not connect to {cdp_endpoint(cdp)}. Start Chrome/Edge with "
                         "--remote-debugging-port=9222, open lincoln.ac.nz, pass any check, then re-run.")
            browser, page = conn
            print("Connected via", cdp_endpoint(cdp))
            listing = crawl_listing(page)
            write(LISTCSV, listing, ["url", "title", "subjects", "qualificationType"])
            for i, r in enumerate(listing, 1):
                f = CACHE / f"{slug(r['url'])}.html"
                if f.is_file():
                    continue
                print(f"  [{i}/{len(listing)}] {r['title']}", flush=True)
                page.goto(r["url"], wait_until="domcontentloaded", timeout=90000)
                wait_for_cloudflare_clear(page, max_seconds=120)
                try:
                    page.wait_for_selector("#entry-requirements-tab", timeout=30000)
                except Exception:
                    print("    (no entry-requirements tab on this page)")
                f.write_text(page.content(), encoding="utf-8")
                time.sleep(1.5)
            browser.close()  # CDP: disconnects, your browser stays open

    out, missing = [], []
    for r in listing:
        f = CACHE / f"{slug(r['url'])}.html"
        if not f.is_file():
            missing.append(r["title"])
            out.append(dict(r))
            continue
        p = parse_programme(f.read_text(encoding="utf-8"))
        out.append({**r, **{k: v for k, v in p.items() if k != "title"}})
    write(OUTCSV, out, COLS)
    write_shared_inputs(listing)
    print(f"Wrote {OUTCSV} ({len(out)} rows; {len(missing)} without a cached page)")


main()
