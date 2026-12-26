UNIVERSITY_NAME=Middlesex University

STRATEGY=DEGREE_SCOPED_PAGINATED

# --- DEGREE_SCOPED_PAGINATED: listing page URLs (one pair per programme) ---




# Legacy single-programme keys (optional fallback):
# LISTING_PROGRAMME=undergraduate
# COURSE_LISTING_PAGE_1=
# COURSE_LISTING_PAGE_2=

# --- ALL_COURSE: saved catalogue HTML (use course_listing/ short names or full paths) ---
# STRATEGY=ALL_COURSE
# COURSE_CATALOGUE_URL=
# COURSE_CATALOGUE_HTML=../course_listing/all_course.html
# UNDERGRADUATE_COURSE_CATALOGUE_HTML=
# POSTGRADUATE_COURSE_CATALOGUE_HTML=
# POSTGRADUATE_RESEARCH_COURSE_CATALOGUE_HTML=
# FOUNDATION_COURSE_CATALOGUE_HTML=

UNIVERSITY_BASE_URL=https://www.mdx.ac.uk

# --- Generated from Template.csv ---
COURSE_LISTING_PAGE_1=https://www.mdx.ac.uk/courses/?page=1
COURSE_LISTING_PAGE_2=https://www.mdx.ac.uk/courses/?page=2


# Optional — only scan matching anchors (blank = all <a href>)
#COURSE_LINK_SELECTOR=

# Course URL path regex (one per line).
COURSE_PATH_PATTERNS="
^/courses/(?:undergraduate|postgraduate|research-degrees|foundation)/[a-z0-9\-]+/?$
"

# --- Study-level URL split (fallback when a catalogue is not degree-scoped) ---
UNDERGRADUATE_URL_PATTERNS="
(?:^|[-_/])(?:bsc|ba|beng|llb|mbchb|moptom|mpharm)(?:[-_/]|$)
"

POSTGRADUATE_URL_PATTERNS="
(?:^|[-_/])(?:msc|mba|llm|pgdip|pgcert|ma)(?:[-_/]|$)
"

POSTGRADUATE_RESEARCH_URL_PATTERNS="
courses-phd
(?:^|[-_/])(?:phd|mres|engd|psychd)(?:[-_/]|$)
"

FOUNDATION_URL_PATTERNS="
foundation
"

EXCLUDED_COURSE_PATHS="
"

EXCLUDED_PATH_PREFIXES="
/courses/short-courses-and-cpd/
"

# --- Course page cleaning (tune using course_detail/ samples) ---
COURSE_PAGE_TITLE_SELECTOR=h1

# generic (default) | utopian (ARU) | plugin | auto
COURSE_CLEAN_ENGINE=generic

# Section wrappers #mdx-* are built by preprocess_course_html_uni() in course_markdown_cleanup.py
COURSE_CLEAN_BLOCKS="
Course details :: .course-details
Entry requirements :: #mdx-entry-requirements
Fees and funding :: #mdx-fees-and-funding
"

COURSE_CLEAN_STRIP_WITHIN="
script
noscript
"

COURSE_CLEAN_EXPAND_TABS=true

# --- Course markdown cleanup (shared/course_markdown_cleanup.py) ---
# level :: heading
COURSE_MARKDOWN_REMOVE_SECTIONS="
4 :: With placement
4 :: With foundation year
3 :: UK students
"

# --- uni_req source URLs (JSON saves without browser URL metadata) ---
# html_stem :: canonical page URL (matches uni_req/*.html filename stem)
UNI_REQ_SOURCE_URLS="
bangladesh-entry :: https://www.mdx.ac.uk/international/support-in-your-countries-and-regions/bangladesh/
english-requirements :: https://www.mdx.ac.uk/international/entry-requirements-for-international-students/english-language-requirements-for-international-students/
scholarships :: https://www.mdx.ac.uk/international/course-fees-and-costs-for-international-students/scholarship-information-for-international-students/
deposit :: https://www.mdx.ac.uk/international/course-fees-and-costs-for-international-students/
"
