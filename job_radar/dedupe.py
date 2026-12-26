"""Recognise the same posting when it appears under different links or titles.

Three checks, cheapest first:
1. canonical URL      same page, different tracking parameters
2. fingerprint        same company and title, different URL
3. fuzzy title match  same company, nearly the same title
"""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "referrer", "source"}
NOISE = set(
    "gmbh ag se kg co mbh ev the m w d f x div gn all genders in im der die und and of for für "
    "werkstudent werkstudentin working student studentische hilfskraft praktikant praktikum "
    "intern internship".split()
)


def canonicalize_url(url):
    """Drop tracking parameters, fragments and trailing slashes; sort the rest."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    query = sorted(
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in TRACKING_KEYS and not key.lower().startswith("utm_")
    )
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def _words(text):
    without_brackets = re.sub(r"\([^)]*\)", " ", str(text or "").lower())
    return re.findall(r"[a-z0-9äöüß+#]+", without_brackets)


def fingerprint(company, title):
    return f"{' '.join(_words(company))}|{' '.join(_words(title))}"


def same_job(company_a, title_a, company_b, title_b, threshold=0.8):
    """True if both postings share an employer and nearly all meaningful title words."""
    if fingerprint(company_a, title_a) == fingerprint(company_b, title_b):
        return True
    employer_a = [w for w in _words(company_a) if w not in NOISE]
    employer_b = [w for w in _words(company_b) if w not in NOISE]
    if not employer_a or not employer_b or employer_a[0] != employer_b[0]:
        return False
    words_a, words_b = set(_words(title_a)) - NOISE, set(_words(title_b)) - NOISE
    if min(len(words_a), len(words_b)) < 2:
        return False  # too little left to compare safely
    return len(words_a & words_b) / len(words_a | words_b) >= threshold


def dedupe(jobs):
    """Return (unique jobs, number dropped). The first copy of a posting wins."""
    unique, seen_urls = [], set()
    for job in jobs:
        key = canonicalize_url(job.url)
        if key and key in seen_urls:
            continue
        if any(same_job(job.company, job.title, u.company, u.title) for u in unique):
            continue
        if key:
            seen_urls.add(key)
        unique.append(job)
    return unique, len(jobs) - len(unique)
