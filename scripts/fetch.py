"""
AI Agent Release Radar - fetcher
Pulls latest items from every source in sources.json, diffs against
data/state.json (last seen id per source), and appends genuinely new
items to data/releases.json (raw, uncurated - the "impact note" field
is left null for a later curation pass).

Usage:
    python scripts/fetch.py            # normal run: only new items
    python scripts/fetch.py --seed     # first run: records current
                                        # state WITHOUT adding to releases.json
                                        # (avoids a historical backlog dump)
"""
import json
import os
import re
import sys
import datetime
import feedparser
import requests
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_PATH = os.path.join(ROOT, "sources.json")
STATE_PATH = os.path.join(ROOT, "data", "state.json")
RELEASES_PATH = os.path.join(ROOT, "data", "releases.json")
LATEST_PATH = os.path.join(ROOT, "data", "latest.json")

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AgentReleaseRadar/1.0)"}
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")  # optional, raises rate limit


def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def fetch_github_releases(src):
    headers = dict(HEADERS)
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    url = f"https://api.github.com/repos/{src['repo']}/releases?per_page=5"
    r = requests.get(url, headers=headers, timeout=20)
    if r.status_code != 200:
        print(f"  [warn] {src['id']}: GitHub API {r.status_code}")
        return []
    items = []
    for rel in r.json():
        if rel.get("draft"):
            continue
        items.append({
            "source_id": src["id"],
            "source_name": src["name"],
            "item_id": str(rel.get("id")),
            "title": rel.get("name") or rel.get("tag_name"),
            "link": rel.get("html_url"),
            "published": rel.get("published_at"),
            "raw_summary": (rel.get("body") or "")[:1500],
        })
    return items


def fetch_rss(src):
    feed = feedparser.parse(src["url"], request_headers=HEADERS)
    items = []
    for entry in feed.entries[:10]:
        items.append({
            "source_id": src["id"],
            "source_name": src["name"],
            "item_id": entry.get("id") or entry.get("link"),
            "title": entry.get("title"),
            "link": entry.get("link"),
            "published": entry.get("published", entry.get("updated", "")),
            "raw_summary": re.sub("<[^<]+?>", "", entry.get("summary", ""))[:1500],
        })
    return items


def fetch_scrape(src):
    """Best-effort generic scrape: grabs the page and lists link-bearing
    headings near the top. Each scrape source may need custom tuning over
    time - this is a reasonable generic starting point."""
    try:
        r = requests.get(src["url"], headers=HEADERS, timeout=20)
        r.raise_for_status()
    except Exception as e:
        print(f"  [warn] {src['id']}: scrape failed ({e})")
        return []
    soup = BeautifulSoup(r.text, "html.parser")
    items = []
    seen_titles = set()
    for tag in soup.find_all(["h1", "h2", "h3", "article"]):
        text = tag.get_text(strip=True)
        if not text or len(text) < 6 or len(text) > 200:
            continue
        if text in seen_titles:
            continue
        seen_titles.add(text)
        link_tag = tag.find("a", href=True)
        link = link_tag["href"] if link_tag else src["url"]
        if link.startswith("/"):
            from urllib.parse import urljoin
            link = urljoin(src["url"], link)
        items.append({
            "source_id": src["id"],
            "source_name": src["name"],
            "item_id": text,
            "title": text,
            "link": link,
            "published": "",
            "raw_summary": "",
        })
        if len(items) >= 8:
            break
    return items


FETCHERS = {
    "github_releases": fetch_github_releases,
    "rss": fetch_rss,
    "scrape": fetch_scrape,
}


def main():
    seed_mode = "--seed" in sys.argv
    sources = load_json(SOURCES_PATH, {})
    state = load_json(STATE_PATH, {})
    releases = load_json(RELEASES_PATH, [])
    latest_snapshot = load_json(LATEST_PATH, {})

    new_items_total = []

    for category, src_list in sources.items():
        for src in src_list:
            fetcher = FETCHERS.get(src["type"])
            if not fetcher:
                continue
            print(f"Fetching {src['name']} ({src['type']})...")
            try:
                items = fetcher(src)
            except Exception as e:
                print(f"  [error] {src['id']}: {e}")
                continue

            seen_ids = set(state.get(src["id"], []))
            fresh = [it for it in items if it["item_id"] not in seen_ids]

            # update state with everything we saw this run (cap history)
            all_ids = list({it["item_id"] for it in items} | seen_ids)
            state[src["id"]] = all_ids[-50:]

            # always refresh the "latest known" snapshot used by the
            # directory cards, regardless of new-vs-seen status
            if items:
                snap = dict(items[0])
                snap["category"] = category
                latest_snapshot[src["id"]] = snap

            if seed_mode:
                continue  # don't add to releases.json on first run

            for it in fresh:
                it["category"] = category
                it["first_seen"] = datetime.datetime.utcnow().isoformat() + "Z"
                it["impact_note"] = None  # filled in by curation pass
                new_items_total.append(it)

    save_json(STATE_PATH, state)
    save_json(LATEST_PATH, latest_snapshot)

    if new_items_total:
        releases = new_items_total + releases  # newest first
        save_json(RELEASES_PATH, releases)

    print(f"\n{'Seeded state, no releases recorded.' if seed_mode else f'{len(new_items_total)} new item(s) added to releases.json.'}")
    return new_items_total


if __name__ == "__main__":
    main()
