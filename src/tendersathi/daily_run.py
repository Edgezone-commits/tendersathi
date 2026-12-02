"""Entry point for the daily GitHub Actions cron (Phase 6).

Runs, in order: ingestion (pick up any tender PDFs forwarded to the Gmail
inbox since the last run), Scout extraction (fill in structured fields for
any tender that doesn't have them yet), the Matcher (re-score every tender
still in `new` status against every company), then the Notifier (email
digest of unnotified matches). The automated scraper
(`tendersathi.ingestion.sources.BolpatraScraper`) still isn't implemented --
see that class's docstring for why -- so `EmailInboxSource` is the
automated-enough middle ground: a human still has to notice a tender and
forward its PDF, but they can do that from anywhere, not only by saving a
file on this machine (`ManualUploadSource` still works too, for anyone who
prefers that).
"""

from __future__ import annotations

import logging
import sys
import tempfile
from pathlib import Path

from tendersathi import config
from tendersathi.agents.matcher import run_matcher
from tendersathi.agents.notifier import get_email_client, run_notifier
from tendersathi.agents.scout import run_scout
from tendersathi.db.client import get_supabase_client
from tendersathi.ingestion.pipeline import run_ingestion
from tendersathi.ingestion.sources import EmailInboxSource
from tendersathi.llm import get_llm_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main() -> int:
    """Run ingestion + Scout + matcher + notifier against real clients.

    Returns an exit code.
    """
    client = get_supabase_client()
    try:
        email_source = EmailInboxSource(
            address=config.GMAIL_ADDRESS,
            app_password=config.GMAIL_APP_PASSWORD,
            download_dir=Path(tempfile.mkdtemp(prefix="tendersathi-email-")),
        )
        ingestion_stats = run_ingestion(client, email_source)
        logger.info("Ingestion run finished: %s", ingestion_stats)

        scout_stats = run_scout(client, get_llm_client())
        logger.info("Scout extraction run finished: %s", scout_stats)

        matcher_stats = run_matcher(client)
        logger.info("Matcher run finished: %s", matcher_stats)

        email_client = get_email_client()
        notifier_stats = run_notifier(client, email_client)
        logger.info("Notifier run finished: %s", notifier_stats)
    except Exception:
        logger.exception("Daily run failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
