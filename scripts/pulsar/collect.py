#!/usr/bin/env python3
"""Fetch arxiv RSS → keyword filter A → dedup against seen_ids.json → return list.

Usage:
    python3 scripts/pulsar/collect.py            # → stdout JSON list
    python3 scripts/pulsar/collect.py > out.json # save for next stage

Pure stdlib (urllib + xml.etree). No external deps.
"""
from __future__ import annotations
import datetime
from email.utils import parsedate_to_datetime
import json
import os
import re
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _arxiv_announcement import fetch_announcement_xml
from _arxiv_submissions import fetch_submissions
from _config import (
    ARXIV_FEEDS, KEYWORDS_A, KEYWORDS_B_BOOST, KEYWORDS_C_REJECT,
    DEDUP_FILE, DEDUP_WINDOW_DAYS, SKIP_WEEKENDS, today_str,
)


def fetch_rss(url: str, timeout: int = 30) -> str:
    """Fetch RSS feed. Returns body text or empty string on error.

    Prints the HTTP status, final URL and byte count on every fetch. Ported from
    the physics-gen sibling, which added it after 2026-09-08/09: the retired
    export.arxiv.org mirror answered 200 with a valid-but-empty channel, so there
    was no exception to log, and the run printed "Fetched: 0 papers across 7
    feeds" and exited 0. A redirect or an empty 200 is invisible without this.
    """
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 PulsarSpatial/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if url in ARXIV_FEEDS.values() and (r.status != 200 or r.geturl() != url):
                raise ValueError("unexpected arXiv RSS response")
            body = r.read().decode("utf-8", errors="replace")
            final = r.geturl()
            note = f" -> {final}" if final != url else ""
            print(f"    HTTP {r.status} {url}{note} ({len(body)}B)", file=sys.stderr)
            return body
    except urllib.error.HTTPError as e:
        print(f"    HTTP {e.code} {url}: {e.reason}", file=sys.stderr)
        return ""
    except Exception as e:
        print(f"    ERR  {url}: {type(e).__name__}: {e}", file=sys.stderr)
        return ""


# https://blog.arxiv.org/2026/11/25/holiday-announcement-schedule/
# Eastern Sunday mailings move to Monday 20:00 ET. Only the intervening
# Monday's RSS edition is affected. Never infer a holiday from empty XML.
DEFERRED_RSS = {"2026-12-28": "2026-12-28T20:00:00-05:00",
                "2027-01-04": "2027-01-04T20:00:00-05:00"}


def verified_deferral(day: str, feeds: dict[str, str], *, now=None) -> bool:
    if day not in DEFERRED_RSS or not feeds or set(feeds) != set(ARXIV_FEEDS):
        return False
    if now is None:
        now = datetime.datetime.now(datetime.timezone.utc)
    if now >= datetime.datetime.fromisoformat(DEFERRED_RSS[day]):
        return False
    midnight = datetime.datetime.fromisoformat(day + "T00:00:00-05:00")
    for category, body in feeds.items():
        try:
            root = ET.fromstring(body)
            channels = root.findall("channel")
            if root.tag != "rss" or len(channels) != 1 or any(
                    e.tag.split("}")[-1] in ("item", "entry") for e in root.iter()):
                return False
            channel = channels[0]
            if any(len(channel.findall(tag)) != 1 for tag in
                   ("title", "link", "pubDate", "lastBuildDate")):
                return False
            if (channel.findtext("title") != f"{category} updates on arXiv.org"
                    or channel.findtext("link") not in
                    (f"http://rss.arxiv.org/rss/{category}", ARXIV_FEEDS[category])
                    or parsedate_to_datetime(channel.findtext("pubDate")) != midnight
                    or not midnight <= parsedate_to_datetime(channel.findtext("lastBuildDate")) <= now):
                return False
        except (ET.ParseError, ValueError, TypeError, OverflowError):
            return False
    return True


def parse_arxiv_rss(xml_text: str) -> list[dict]:
    """Parse arxiv RSS 2.0. Return list of {id, title, abstract, link, category}."""
    if not xml_text.strip():
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        print(f"  WARN: XML parse error: {e}", file=sys.stderr)
        return []

    out = []
    # RSS items live at channel/item; arxiv uses dc namespace
    ns = {"dc": "http://purl.org/dc/elements/1.1/"}
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        desc = (item.findtext("description") or "").strip()
        link = (item.findtext("link") or "").strip()
        # arxiv ID from link: http://arxiv.org/abs/2511.12345
        m = re.search(r"abs/(\d{4}\.\d{4,5})", link)
        arxiv_id = m.group(1) if m else link.rsplit("/", 1)[-1]
        out.append({
            "id": arxiv_id,
            "title": title,
            "abstract": _strip_html(desc),
            "link": link,
        })
    return out


def _strip_html(s: str) -> str:
    """Best-effort HTML strip for arxiv abstracts."""
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def passes_keyword_a(paper: dict) -> bool:
    """Layer A: at least one keyword in title OR abstract."""
    text = (paper["title"] + " " + paper["abstract"]).lower()
    return any(kw.lower() in text for kw in KEYWORDS_A)


def fails_keyword_c(paper: dict) -> bool:
    """Layer C: any reject keyword in title → drop."""
    title = paper["title"].lower()
    return any(kw.lower() in title for kw in KEYWORDS_C_REJECT)


def has_boost(paper: dict) -> bool:
    """Layer B: title has production / aerial / benchmark signal → boost priority."""
    title = paper["title"].lower()
    return any(kw.lower() in title for kw in KEYWORDS_B_BOOST)


def load_seen() -> dict[str, str]:
    """Load dedup cache. Format: {arxiv_id: date_seen}."""
    if not DEDUP_FILE.exists():
        return {}
    try:
        return json.loads(DEDUP_FILE.read_text())
    except Exception:
        return {}


def save_seen(seen: dict[str, str]) -> None:
    """Save dedup cache, pruning entries older than DEDUP_WINDOW_DAYS."""
    cutoff = datetime.date.today() - datetime.timedelta(days=DEDUP_WINDOW_DAYS)
    pruned = {k: v for k, v in seen.items() if v >= cutoff.isoformat()}
    DEDUP_FILE.parent.mkdir(parents=True, exist_ok=True)
    DEDUP_FILE.write_text(json.dumps(pruned, indent=2))


def collect_today() -> list[dict]:
    """Main: fetch all RSS, apply A/C filter, dedup, return new papers."""
    today = today_str()

    # Skip weekends (arxiv doesn't post Sat/Sun)
    if SKIP_WEEKENDS:
        dt = datetime.date.fromisoformat(today)
        if dt.weekday() >= 5:
            print(f"  SKIP: {today} is weekend", file=sys.stderr)
            return []

    seen = load_seen()
    all_papers = []
    cat_counts = {}
    empty_feeds = {}
    replay = bool(os.environ.get("SPATIAL_BATCH_SHA256"))

    for category, url in ARXIV_FEEDS.items():
        # A replay uses one exact official edition across all categories.
        # A fresh live feed can belong to a different day.
        xml = (fetch_announcement_xml(category, datetime.date.fromisoformat(today))
               if replay else fetch_rss(url))
        papers = parse_arxiv_rss(xml)
        if not replay and not papers:
            empty_feeds[category] = xml
        if replay and not papers:
            raise ValueError(f"arXiv edition is empty for {category}")
        for p in papers:
            p["category"] = category
        all_papers.extend(papers)
        cat_counts[category] = len(papers)

    print(f"  Fetched: {sum(cat_counts.values())} papers across {len(ARXIV_FEEDS)} feeds", file=sys.stderr)
    for c, n in cat_counts.items():
        print(f"    {c}: {n}", file=sys.stderr)

    if not all_papers and not replay and verified_deferral(today, empty_feeds):
        print(f"arXiv deferred: {len(empty_feeds)} verified empty feeds for {today}, "
              f"next announcement {DEFERRED_RSS[today]}. No papers counted.", file=sys.stderr)
        return []
    if not all_papers:
        expected = datetime.date.fromisoformat(today) - datetime.timedelta(days=1)
        print(f"  RSS empty; verifying official arXiv edition {expected}", file=sys.stderr)
        for category in ARXIV_FEEDS:
            try:
                edition = fetch_announcement_xml(category, expected, datetime.date.fromisoformat(today))
            except ValueError as exc:
                if replay or str(exc) != f"arXiv {category} has no verified edition for {expected}":
                    raise
                # Replace the entire window. Never combine two date conventions.
                all_papers, proof = fetch_submissions(list(ARXIV_FEEDS), datetime.date.fromisoformat(today))
                print("  Official arXiv submissions:", proof, file=sys.stderr)
                break
            papers = parse_arxiv_rss(edition)
            for paper in papers:
                paper["category"] = category
            all_papers.extend(papers)

    # Within-day dedup across feeds: arxiv cross-lists the same paper under
    # multiple categories (e.g. cs.RO AND cs.CV), so the raw union double-counts
    # it — inflating the daily total, double-spending qwen calls, and letting one
    # cross-listed ⚡ appear twice. Keep the first occurrence (ARXIV_FEEDS order
    # is priority: cs.RO > cs.CV > cs.AI > cs.LG).
    deduped, seen_today = [], set()
    for p in all_papers:
        if p["id"] in seen_today:
            continue
        seen_today.add(p["id"])
        deduped.append(p)
    if len(deduped) < len(all_papers):
        print(f"  Cross-feed dedup: {len(all_papers)} → {len(deduped)} "
              f"(dropped {len(all_papers) - len(deduped)} cross-listed dupes)", file=sys.stderr)
    all_papers = deduped

    # Dedup against seen
    new_papers = [p for p in all_papers if p["id"] not in seen]
    print(f"  After dedup: {len(new_papers)} new (was {len(all_papers)})", file=sys.stderr)

    # Layer A: must contain spatial AI keyword
    pass_a = [p for p in new_papers if passes_keyword_a(p)]
    print(f"  Pass keyword-A filter: {len(pass_a)}", file=sys.stderr)

    # Layer C: drop reject titles
    final = [p for p in pass_a if not fails_keyword_c(p)]
    print(f"  Pass keyword-C reject: {len(final)}", file=sys.stderr)

    # Tag boost flag
    for p in final:
        p["boost"] = has_boost(p)

    # The orchestrator records only completed ratings after posting succeeds.
    print(f"  Total to rate: {len(final)}", file=sys.stderr)
    return final


def main() -> int:
    papers = collect_today()
    print(json.dumps(papers, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
