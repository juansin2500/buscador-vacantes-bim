"""Export SQLite jobs database to docs/jobs.json for GitHub Pages.

Usage:
  python export_static.py            # Export current SQLite DB to docs/jobs.json
  python export_static.py --scrape   # Run headless scraper first, then export
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import database as db
import scraper

BASE_DIR = Path(__file__).resolve().parent
DOCS_DIR = BASE_DIR / "docs"
OUTPUT_JSON = DOCS_DIR / "jobs.json"


def export_jobs_json() -> Path:
    db.init_db()
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    jobs = db.list_jobs(include_discarded=True, sort_by="affinity_date")
    stats = db.get_stats()

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "stats": {
            "total": len(jobs),
            "tools": stats.get("tools", []),
            "last_run": stats.get("last_run"),
        },
        "jobs": [
            {
                "id": j["dedup_hash"],
                "title": j["title"],
                "company": j["company"],
                "location": j["location"],
                "region": j["region"],
                "modality": j["modality"],
                "language": j["language"],
                "source": j["source"],
                "url": j["url"],
                "published_date": j["published_date"],
                "salary": j["salary"],
                "description": (j["description"] or "")[:1200],
                "tools": j["tools"],
                "affinity": j["affinity"],
                "affinity_notes": j["affinity_notes"],
            }
            for j in jobs
        ],
    }

    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Exportadas {len(jobs)} vacantes a {OUTPUT_JSON}")
    return OUTPUT_JSON


def main() -> None:
    parser = argparse.ArgumentParser(description="Exporta vacantes a docs/jobs.json para GitHub Pages")
    parser.add_argument("--scrape", action="store_true", help="Ejecuta el scraper antes de exportar")
    args = parser.parse_args()

    if args.scrape:
        scraper.run_scrape()

    export_jobs_json()


if __name__ == "__main__":
    main()
