"""Job sources. Every parser is a pure function, so it can be tested offline."""
import base64
import html
import re
import sys
import time
import xml.etree.ElementTree as ET

import requests

from .models import Job

TIMEOUT = (5, 15)
HEADERS = {"User-Agent": "job-radar/1.0 (personal job search, low volume)"}

# --- Bundesagentur für Arbeit (German federal employment agency) -------------
BA_BASE = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc"
BA_HEADERS = {**HEADERS, "X-API-Key": "jobboerse-jobsuche"}  # public client id, not a secret


def parse_ba(data):
    """Read both response shapes: v6 'ergebnisliste' and v4 'stellenangebote'."""
    jobs = []
    for item in data.get("ergebnisliste") or data.get("stellenangebote") or []:
        ref = item.get("referenznummer") or item.get("refnr")
        if not ref:
            continue
        places = item.get("stellenlokationen") or []
        address = (places[0].get("adresse") or {}) if places else (item.get("arbeitsort") or {})
        jobs.append(Job(
            source="Bundesagentur",
            company=item.get("firma") or item.get("arbeitgeber") or "Unknown",
            title=item.get("stellenangebotsTitel") or item.get("titel") or "",
            url=f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}",
            location=address.get("ort", ""),
        ))
    return jobs


def parse_ba_detail(data):
    """The API has used two names for this field; accept both."""
    return data.get("stellenangebotsBeschreibung") or data.get("stellenbeschreibung") or ""


def fetch_ba(session, search, max_details=20):
    params = {"was": search["query"], "wo": search["city"], "umkreis": search.get("radius_km", 30),
              "size": 25, "veroeffentlichtseit": search.get("max_age_days", 14)}
    response = session.get(f"{BA_BASE}/v6/jobs", params=params, headers=BA_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    jobs = parse_ba(response.json())
    for job in jobs[:max_details]:
        ref = base64.b64encode(job.url.rsplit("/", 1)[1].encode()).decode()
        detail = session.get(f"{BA_BASE}/v4/jobdetails/{ref}", headers=BA_HEADERS, timeout=TIMEOUT)
        if detail.ok:
            job.description = parse_ba_detail(detail.json())
        time.sleep(0.3)  # stay polite
    return jobs


# --- Company career feeds ----------------------------------------------------
def _plain(text):
    """HTML to text. Greenhouse escapes its HTML once more, hence the second unescape."""
    without_tags = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", html.unescape(without_tags)).strip()


def parse_personio(content, feed):
    return [
        Job("Personio", feed["company"], p.findtext("name") or "",
            f"https://{feed['slug']}.jobs.personio.de/job/{p.findtext('id')}",
            p.findtext("office") or "",
            _plain(" ".join(v.text or "" for v in p.iter("value"))))
        for p in ET.fromstring(content).findall("position")
    ]


def parse_greenhouse(data, feed):
    return [
        Job("Greenhouse", feed["company"], j.get("title", ""), j.get("absolute_url", ""),
            (j.get("location") or {}).get("name", ""), _plain(j.get("content")))
        for j in data.get("jobs", [])
    ]


def parse_lever(data, feed):
    return [
        Job("Lever", feed["company"], j.get("text", ""), j.get("hostedUrl", ""),
            (j.get("categories") or {}).get("location", ""), j.get("descriptionPlain") or "")
        for j in data
    ]


def parse_recruitee(data, feed):
    return [
        Job("Recruitee", feed["company"], j.get("title", ""), j.get("careers_url", ""),
            j.get("location") or j.get("city") or "", _plain(j.get("description")))
        for j in data.get("offers", [])
    ]


def parse_ashby(data, feed):
    return [
        Job("Ashby", feed["company"], j.get("title", ""), j.get("jobUrl", ""),
            j.get("location") or "", j.get("descriptionPlain") or "")
        for j in data.get("jobs", []) if j.get("isListed", True)
    ]


FEEDS = {  # type: (URL template, parser, reads JSON?)
    "personio": ("https://{slug}.jobs.personio.de/xml?language=en", parse_personio, False),
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true", parse_greenhouse, True),
    "lever": ("https://api.lever.co/v0/postings/{slug}?mode=json", parse_lever, True),
    "recruitee": ("https://{slug}.recruitee.com/api/offers/", parse_recruitee, True),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{slug}", parse_ashby, True),
}


def fetch_feed(session, feed):
    template, parse, is_json = FEEDS[feed["type"]]
    response = session.get(template.format(slug=feed["slug"]), headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return parse(response.json() if is_json else response.content, feed)


def collect(profile, session=None, log=lambda m: print(m, file=sys.stderr)):
    """Ask every source. One broken source is logged and skipped, never fatal."""
    session = session or requests.Session()
    tasks = [(f"BA {s['query']}/{s['city']}", fetch_ba, s) for s in profile["searches"]]
    tasks += [(f"feed {f['company']}", fetch_feed, f) for f in profile["feeds"]]
    jobs = []
    for name, fetch, settings in tasks:
        try:
            found = fetch(session, settings)
        except Exception as error:  # network, HTTP, changed format, bad config
            log(f"[skip] {name}: {type(error).__name__}: {str(error)[:120]}")
            continue
        log(f"[ok]   {name}: {len(found)}")
        jobs += found
    return jobs
