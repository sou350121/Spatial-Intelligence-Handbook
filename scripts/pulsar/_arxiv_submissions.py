"""Bounded live fallback for empty arXiv feeds. Submission time is not an announcement."""
import hashlib
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ATOM = "{http://www.w3.org/2005/Atom}"
OS = "{http://a9.com/-/spec/opensearch/1.1/}"
ARXIV = "{http://arxiv.org/schemas/atom}"
LIMIT = 2000
MAX_BYTES = 16 * 1024 * 1024


def query_for(cats, start, end):
    if not cats or any(not re.fullmatch(r"[a-z]+\.[A-Z]{2}", cat) for cat in cats):
        raise ValueError("Invalid category")
    return "(" + " OR ".join("cat:" + c for c in cats) + (
        f") AND submittedDate:[{start:%Y%m%d%H%M} TO {end:%Y%m%d%H%M}]")


def field(node, tag):
    values = node.findall(tag)
    if len(values) != 1 or not (values[0].text or "").strip():
        raise ValueError("Missing or ambiguous field " + tag)
    return " ".join(values[0].text.split())


def timestamp(node, tag):
    return datetime.strptime(field(node, ATOM + tag), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def parse_feed(body, cats, start, end, now):
    if len(body) > MAX_BYTES or b"<!DOCTYPE" in body:
        raise ValueError("Invalid arXiv XML")
    feed = ET.fromstring(body.decode("utf-8"))
    query = query_for(cats, start, end).replace("[", '"').replace("]", '"')
    expected = f"arXiv Query: search_query={query}&id_list=&start=0&max_results={LIMIT}"
    if feed.tag != ATOM + "feed" or field(feed, ATOM + "title") != expected:
        raise ValueError("arXiv query mismatch")
    entries = feed.findall(ATOM + "entry")
    if (field(feed, OS + "startIndex") != "0" or field(feed, OS + "itemsPerPage") != str(LIMIT)
            or not 0 < len(entries) <= LIMIT or field(feed, OS + "totalResults") != str(len(entries))):
        raise ValueError("Empty or incomplete arXiv response")
    seen = set()
    papers = []
    for item in entries:
        match = re.fullmatch(r"https?://arxiv\.org/abs/(\d{4}\.\d{5})(v[1-9]\d*)", field(item, ATOM + "id"))
        if not match or match[1] in seen:
            raise ValueError("Invalid or duplicate paper ID")
        pid, version = match.groups()
        seen.add(pid)
        link = f"https://arxiv.org/abs/{pid}{version}"
        if [a.get("href") for a in item.findall(ATOM + "link") if a.get("rel") == "alternate"] != [link]:
            raise ValueError("Versioned link mismatch")
        published, updated = timestamp(item, "published"), timestamp(item, "updated")
        if not (start <= published < end + timedelta(minutes=1) and published <= updated <= now):
            raise ValueError("Invalid arXiv submission or update date")
        terms = {c.get("term") for c in item.findall(ATOM + "category")}
        relevant = [c for c in cats if c in terms]
        primary = item.findall(ARXIV + "primary_category")
        if not relevant or len(primary) != 1 or not primary[0].get("term") or primary[0].get("term") not in terms:
            raise ValueError("Category mismatch")
        if not any((a.text or "").strip() for a in item.findall(ATOM + "author/" + ATOM + "name")):
            raise ValueError("Missing author")
        title, abstract = field(item, ATOM + "title"), field(item, ATOM + "summary")
        comment = item.findtext(ARXIV + "comment", "")
        if re.search(r"\bwithdrawn\b", title + " " + comment + " " + abstract, re.I):
            continue
        papers.append(dict(id=pid, title=title, abstract=abstract, link=link, version=version,
                           category=relevant[0], categories=relevant, submitted=published.isoformat()))
    if not papers:
        raise ValueError("No eligible submissions")
    return papers, dict(transport="official_search_api", start_utc=start.isoformat(),
                        end_exclusive_utc=(end + timedelta(minutes=1)).isoformat(),
                        total=len(entries), sha256=hashlib.sha256(body).hexdigest())


def fetch_submissions(cats, day, hours=None):
    now = datetime.now(timezone.utc)
    if os.environ.get("SPATIAL_BATCH_SHA256") or day != (now + timedelta(hours=8)).date():
        raise ValueError("Live submissions cannot substitute a historical edition")
    minute = now.replace(second=0, microsecond=0)
    start = (minute - timedelta(hours=hours) + timedelta(minutes=1) if hours else
             datetime.combine(day - timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc))
    end = minute - timedelta(minutes=1)
    url = "https://export.arxiv.org/api/query?" + urlencode(dict(
        search_query=query_for(cats, start, end), sortBy="submittedDate",
        sortOrder="descending", start=0, max_results=LIMIT))
    with urlopen(Request(url, headers={"User-Agent": "Pulsar Spatial arXiv announcements/1.0"}), timeout=45) as response:
        if (response.status != 200 or response.geturl() != url
                or response.headers.get_content_type() != "application/atom+xml"):
            raise ValueError("Unexpected arXiv search response")
        body = response.read(MAX_BYTES + 1)
    return parse_feed(body, cats, start, end, now)
