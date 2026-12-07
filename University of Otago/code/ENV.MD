UNIVERSITY_NAME=University of Otago
STRATEGY=ALL_COURSE
COURSE_CATALOGUE_URL=https://www.otago.ac.nz/study/qualifications
COURSE_CATALOGUE_HTML=../course_listing/all_course.html
UNIVERSITY_BASE_URL=https://www.otago.ac.nz
# Operator-curated course list: Otago_courses.csv (university root). output/course_urls.csv
# and the per-level CSVs are generated from it, not from a listing scrape.
COURSE_PATH_PATTERNS="
^/study/qualifications/[^/?#]+(?:/[^/?#]+)?/?$
"
UNDERGRADUATE_URL_PATTERNS="
bachelor-of
health-sciences-first-year
"
POSTGRADUATE_URL_PATTERNS="
master-of
postgraduate
graduate-diploma
graduate-certificate
"
POSTGRADUATE_RESEARCH_URL_PATTERNS="
doctor-of
higher-doctorate
"
FOUNDATION_URL_PATTERNS="
foundation
"
EXCLUDED_COURSE_PATHS="
"
EXCLUDED_PATH_PREFIXES="
"
# --- Download via your own browser over CDP (start it with --remote-debugging-port=9222) ---
COURSE_DOWNLOAD_USE_DEVICE_PROFILE=false
COURSE_DOWNLOAD_CDP_URL=http://127.0.0.1:9222
COURSE_DOWNLOAD_CLOUDFLARE_WARMUP=false
COURSE_DOWNLOAD_CLOUDFLARE_AUTO_CLICK=false
COURSE_DOWNLOAD_HEADLESS=false
COURSE_PAGE_TITLE_SELECTOR=h1
COURSE_CLEAN_ENGINE=generic
# .otago-key-facts is built by preprocess_course_html_uni() in course_markdown_cleanup.py
# from the qualification info bar (duration, international fee, start dates).
COURSE_CLEAN_BLOCKS="
Course overview :: .qualification-info-bar__overview
Key facts :: .otago-key-facts
Entry requirements :: #entry-requirements
Admission requirements :: .otago-admission
Key dates :: #key-dates
Fees and scholarships :: #fees-and-scholarships
"
COURSE_CLEAN_STRIP_WITHIN="
script
noscript
nav
footer
button
svg
"
COURSE_CLEAN_EXPAND_TABS=true
COURSE_MARKDOWN_REMOVE_SECTIONS="
4 :: Domestic students
3 :: Domestic application dates
4 :: Student loans and allowances
"
UNI_REQ_SOURCE_URLS="
bangladesh-entry :: https://www.otago.ac.nz/international/future-students/entrance-requirements/international-entrance-requirements
english-requirements :: https://www.otago.ac.nz/international/future-students/entrance-requirements/language-requirements
scholarships :: https://www.otago.ac.nz/international/future-students/fees-scholarships/international-scholarships
deposit ::
"
