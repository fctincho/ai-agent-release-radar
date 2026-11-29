"""
AI Agent Release Radar - static site generator
Reads sources.json + data/releases.json and renders site/index.html:
a directory of tracked tools grouped by category, each showing its most
recent known release, plus a "Recent Releases" feed below.

Run after scripts/fetch.py on every pipeline run.
"""
import json
import os
import html
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_PATH = os.path.join(ROOT, "sources.json")
RELEASES_PATH = os.path.join(ROOT, "data", "releases.json")
LATEST_PATH = os.path.join(ROOT, "data", "latest.json")
SITE_PATH = os.path.join(ROOT, "docs", "index.html")

CATEGORY_LABELS = {
    "agent_frameworks": "Agent Frameworks",
    "agentic_coding_tools": "Agentic Coding Tools",
    "mcp_ecosystem": "MCP Ecosystem",
    "model_apis": "Model APIs",
}


def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def latest_per_source(releases):
    latest = {}
    for item in releases:  # releases.json is newest-first
        sid = item["source_id"]
        if sid not in latest:
            latest[sid] = item
    return latest


def esc(s):
    return html.escape(s or "")


def render():
    sources = load_json(SOURCES_PATH, {})
    releases = load_json(RELEASES_PATH, [])
    latest_releases = latest_per_source(releases)
    latest_snapshot = load_json(LATEST_PATH, {})
    # prefer a curated "new release" entry if we have one, else fall back
    # to the latest-known snapshot (always present once fetch.py has run)
    latest = {**latest_snapshot, **latest_releases}

    cards_html = []
    for category, src_list in sources.items():
        label = CATEGORY_LABELS.get(category, category)
        tool_cards = []
        for src in src_list:
            rel = latest.get(src["id"])
            if rel:
                title = esc(rel["title"])
                link = esc(rel["link"])
                published = esc(rel.get("published", "")[:10])
                impact = esc(rel.get("impact_note") or "")
                impact_html = f'<p class="impact">{impact}</p>' if impact else ""
                body = f'''
                <p class="latest"><a href="{link}" target="_blank">{title}</a></p>
                <p class="meta">{published}</p>
                {impact_html}'''
            else:
                body = '<p class="meta">No tracked releases yet.</p>'
            tool_cards.append(f'''
            <div class="card">
              <h3>{esc(src["name"])}</h3>
              {body}
            </div>''')
        cards_html.append(f'''
        <section>
          <h2>{esc(label)}</h2>
          <div class="grid">{"".join(tool_cards)}</div>
        </section>''')

    feed_items = []
    for item in releases[:30]:
        feed_items.append(f'''
        <li>
          <span class="src">{esc(item["source_name"])}</span>
          <a href="{esc(item["link"])}" target="_blank">{esc(item["title"])}</a>
          <span class="date">{esc(item.get("published", "")[:10])}</span>
          {f'<p class="impact">{esc(item["impact_note"])}</p>' if item.get("impact_note") else ""}
        </li>''')

    updated = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    doc = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Agent Release Radar</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ background:#0b0d10; color:#e6e8eb; font-family:-apple-system,Segoe UI,Inter,sans-serif; margin:0; }}
  header {{ padding:40px 24px 20px; max-width:1100px; margin:0 auto; }}
  header h1 {{ font-size:28px; margin:0 0 6px; }}
  header p {{ color:#9aa3ad; margin:0; }}
  main {{ max-width:1100px; margin:0 auto; padding:0 24px 60px; }}
  section {{ margin-top:36px; }}
  section h2 {{ font-size:18px; color:#8ab4ff; border-bottom:1px solid #1e2328; padding-bottom:8px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin-top:14px; }}
  .card {{ background:#131619; border:1px solid #1e2328; border-radius:10px; padding:16px; }}
  .card h3 {{ margin:0 0 8px; font-size:15px; }}
  .card a {{ color:#e6e8eb; text-decoration:none; font-weight:500; }}
  .card a:hover {{ color:#8ab4ff; }}
  .meta {{ color:#6f7882; font-size:12px; margin:4px 0 0; }}
  .impact {{ color:#9aa3ad; font-size:12.5px; margin:6px 0 0; font-style:italic; }}
  ul.feed {{ list-style:none; padding:0; margin:14px 0 0; }}
  ul.feed li {{ padding:10px 0; border-bottom:1px solid #1e2328; font-size:14px; }}
  ul.feed .src {{ color:#8ab4ff; font-size:12px; text-transform:uppercase; letter-spacing:.04em; display:block; }}
  ul.feed a {{ color:#e6e8eb; text-decoration:none; }}
  ul.feed a:hover {{ color:#8ab4ff; }}
  ul.feed .date {{ color:#6f7882; font-size:12px; margin-left:8px; }}
  footer {{ text-align:center; color:#6f7882; font-size:12px; padding:20px; }}
</style>
</head>
<body>
<header>
  <h1>🛰️ AI Agent Release Radar</h1>
  <p>Tracking releases across agent frameworks, agentic coding tools, the MCP ecosystem, and the model APIs that power them. Updated {updated}.</p>
</header>
<main>
  {"".join(cards_html)}
  <section>
    <h2>Recent Releases</h2>
    <ul class="feed">{"".join(feed_items)}</ul>
  </section>
</main>
<footer>AI Agent Release Radar &middot; auto-generated</footer>
</body>
</html>'''

    os.makedirs(os.path.dirname(SITE_PATH), exist_ok=True)
    with open(SITE_PATH, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"Wrote {SITE_PATH}")


if __name__ == "__main__":
    render()
