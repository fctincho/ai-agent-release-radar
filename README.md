# AI Agent Release Radar

Tracks new releases across the AI agent / vibe-coding stack — agent
frameworks, agentic coding tools, the MCP ecosystem, and the model APIs
that power them — and layers a short "why it matters for builders" note
on top of each raw release (the thing generic changelog aggregators
don't do).

## Structure
- `sources.json` — curated list of tracked tools/companies by category.
- `scripts/fetch.py` — pulls latest items per source, diffs against
  `data/state.json`, appends genuinely new ones to `data/releases.json`
  (raw, uncurated).
- `scripts/build_site.py` — renders `site/index.html`, a static
  directory + recent-releases feed, from the same data.
- Curation (the "impact_note" field on each release) is filled in by an
  agent pass after `fetch.py` runs, then the digest is posted to the
  distribution channel(s).

## Pipeline (one run)
1. `python scripts/fetch.py` → new raw items appended to `data/releases.json`.
2. Agent pass: for each new item, write a 1-2 sentence impact note
   (breaking changes, migration notes, what it unlocks for agent
   builders specifically) into that item's `impact_note` field.
3. `python scripts/build_site.py` → regenerate `site/index.html`.
4. Commit + push (triggers static hosting deploy).
5. Compose and send the digest (Telegram channel / other channels) from
   this run's new items + their impact notes.

## Setup
```
python3 -m venv .venv
source .venv/Scripts/activate   # or .venv/bin/activate on linux/mac
pip install -r requirements.txt
python scripts/fetch.py --seed  # first run only: records current state
                                 # without dumping historical backlog
```
