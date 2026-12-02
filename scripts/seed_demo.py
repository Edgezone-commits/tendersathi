"""Seed clearly-labelled demo data so the live frontend doesn't look empty.

Creates two demo companies and ingests+extracts+scores the sample tenders
in `data/samples/` against them, so the dashboard, tenders list, and match
scores all show something real to a recruiter clicking through the live
demo cold.

Idempotent -- safe to run more than once: companies are get-or-created by
name, tender ingestion dedups by file-content fingerprint (same as any
other source), and extraction/matching both skip what's already done.

Usage:
    uv run python scripts/seed_demo.py            # create/update demo data
    uv run python scripts/seed_demo.py --reset     # remove only the demo companies

`--reset` removes the two demo companies (their matches cascade-delete with
them) but deliberately leaves the sample tenders in place -- they're shared
fixtures also used by the evals and already live in the database, not
demo-exclusive data.
"""

from __future__ import annotations

import sys
from pathlib import Path

from supabase import Client
from tendersathi.agents.matcher import run_matcher
from tendersathi.agents.scout import run_scout
from tendersathi.db import companies as companies_db
from tendersathi.db.client import get_supabase_client
from tendersathi.ingestion.pipeline import run_ingestion
from tendersathi.ingestion.sources import ManualUploadSource
from tendersathi.llm import get_llm_client

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"

# Named with a "Demo " prefix on purpose -- the frontend detects demo
# companies by that prefix alone (frontend/lib/api.ts's isDemoCompany)
# rather than a new schema column, and this script's --reset relies on the
# same prefix to know what it's allowed to delete. Deliberately mismatched
# sectors (one medical, one IT) so the demo shows a strong match and a weak
# one, not five identical perfect scores.
DEMO_COMPANIES = [
    {
        "name": "Demo Medical Suppliers Pvt. Ltd.",
        "sector": "Medical Supplies",
        "annual_turnover": 50_000_000.0,
        "licence_class": "A",
        "districts": ["Makawanpur", "Kathmandu"],
    },
    {
        "name": "Demo IT Solutions Pvt. Ltd.",
        "sector": "IT Equipment",
        "annual_turnover": 5_000_000.0,
        "licence_class": "B",
        "districts": ["Kathmandu"],
    },
]


def _get_or_create_demo_company(client: Client, spec: dict) -> str:
    existing = companies_db.get_company_by_name(client, spec["name"])
    if existing is not None:
        return existing.id
    return companies_db.create_company(
        client,
        spec["name"],
        sector=spec["sector"],
        annual_turnover=spec["annual_turnover"],
        licence_class=spec["licence_class"],
        districts=spec["districts"],
    )


def seed(client: Client) -> None:
    """Create the demo companies, then ingest/extract/score the sample tenders."""
    for spec in DEMO_COMPANIES:
        company_id = _get_or_create_demo_company(client, spec)
        print(f"Demo company ready: {spec['name']} ({company_id})")

    ingestion_stats = run_ingestion(client, ManualUploadSource(SAMPLES_DIR))
    print(f"Ingestion: {ingestion_stats}")

    scout_stats = run_scout(client, get_llm_client())
    print(f"Scout extraction: {scout_stats}")

    matcher_stats = run_matcher(client)
    print(f"Matcher: {matcher_stats}")


def reset(client: Client) -> None:
    """Delete only the demo companies (and their matches, via cascade)."""
    for spec in DEMO_COMPANIES:
        existing = companies_db.get_company_by_name(client, spec["name"])
        if existing is not None:
            companies_db.delete_company(client, existing.id)
            print(f"Deleted: {spec['name']}")
        else:
            print(f"Not found, nothing to delete: {spec['name']}")


def main() -> None:
    client = get_supabase_client()
    if "--reset" in sys.argv[1:]:
        reset(client)
    else:
        seed(client)


if __name__ == "__main__":
    main()
