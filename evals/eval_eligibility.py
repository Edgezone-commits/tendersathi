"""Scored offline eval for the Eligibility agent against
`datasets/eligibility_ground_truth.json`.

**The ground truth here is NOT verified.** Every entry was drafted by
reading the sample PDFs' stored page text programmatically (not by a human
checking the real PDF page-by-page), so every "expected_page" is a
best-effort guess, not a confirmed fact -- unlike `scout_ground_truth.json`,
where a fuzzy keyword match tolerates being approximate, an exact page
citation does not. Running this script prints every entry with
`"verified": false` before scoring anything; check each one against the
actual PDF and flip it to `true` in the JSON once confirmed.

Scores two separate things per ground-truth requirement:
- recall: did the Eligibility agent find a requirement matching these
  keywords at all, anywhere in its output for that file?
- citation accuracy: *only* among requirements it found, did it cite the
  expected page? (A requirement never found contributes to recall's
  denominator but not citation accuracy's -- there is no page to grade.)

Same retry-on-rate-limit and `PASS_THRESHOLD` style as `eval_scout.py`,
kept as a separate small helper here rather than a shared one, since
nothing outside the eval scripts needs this exact retry wrapped around
`run_eligibility_check` specifically. Makes real network calls, so it's
not run by pytest/CI -- run it by hand after changing the Eligibility
agent's prompt or model.

Usage:
    uv run python evals/eval_eligibility.py
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import groq

from tendersathi.agents.eligibility import ChecklistItem, run_eligibility_check
from tendersathi.db.models import CompanyRow
from tendersathi.ingestion.pdf_loader import PdfPage, load_pdf_pages
from tendersathi.llm import get_llm_client
from tendersathi.llm.base import LLMClient

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"
DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "eligibility_ground_truth.json"
REPORT_PATH = Path(__file__).resolve().parent / "eligibility_eval_report.json"

PASS_THRESHOLD = 0.5  # loose: this eval exists to catch a regression, not demand perfection

# A placeholder -- requirement status (met/missing/unclear) isn't graded by
# this eval, only whether a requirement was found and cited correctly, so
# no real company profile is needed.
_EVAL_COMPANY = CompanyRow(
    id="eval", name="Eval Co", sector=None, annual_turnover=None, licence_class=None, districts=[]
)

RATE_LIMIT_MAX_ATTEMPTS = 5
RATE_LIMIT_FALLBACK_WAIT_SECONDS = 20.0


def _run_eligibility_with_retry(llm_client: LLMClient, pages: list[PdfPage]) -> list[ChecklistItem]:
    for attempt in range(1, RATE_LIMIT_MAX_ATTEMPTS + 1):
        try:
            return run_eligibility_check(llm_client, pages, _EVAL_COMPANY)
        except groq.RateLimitError as error:
            if attempt == RATE_LIMIT_MAX_ATTEMPTS:
                raise
            match = re.search(r"try again in ([\d.]+)s", str(error))
            wait_seconds = float(match.group(1)) + 1 if match else RATE_LIMIT_FALLBACK_WAIT_SECONDS
            print(f"  Rate limited; waiting {wait_seconds:.1f}s before retrying ...")
            time.sleep(wait_seconds)
    raise AssertionError("unreachable")


def _find_match(
    checklist: list[ChecklistItem], keywords: list[str]
) -> ChecklistItem | None:
    for item in checklist:
        requirement_lower = item.requirement.lower()
        if any(keyword in requirement_lower for keyword in keywords):
            return item
    return None


def _print_unverified_entries(cases: list[dict]) -> None:
    print("NOT YET VERIFIED -- check each against the real PDF before trusting it:")
    for case in cases:
        for requirement in case["requirements"]:
            if not requirement.get("verified", False):
                print(
                    f"  {case['file']}: expected page {requirement['expected_page']}, "
                    f"keywords {requirement['keywords']}"
                )
    print()


def main() -> int:
    llm_client = get_llm_client()
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    _print_unverified_entries(cases)

    results = []
    recall_hits = 0
    citation_hits = 0
    total_requirements = 0

    for case in cases:
        path = SAMPLES_DIR / case["file"]
        print(f"Checking eligibility for {path.name} ...")
        pages = load_pdf_pages(path)
        checklist = _run_eligibility_with_retry(llm_client, pages)

        for requirement in case["requirements"]:
            total_requirements += 1
            match = _find_match(checklist, requirement["keywords"])
            found = match is not None
            citation_correct = found and match.page_number == requirement["expected_page"]
            recall_hits += int(found)
            citation_hits += int(citation_correct)
            results.append(
                {
                    "file": case["file"],
                    "keywords": requirement["keywords"],
                    "expected_page": requirement["expected_page"],
                    "found": found,
                    "found_on_page": match.page_number if match else None,
                    "citation_correct": citation_correct,
                }
            )

    recall = recall_hits / total_requirements
    citation_accuracy = citation_hits / recall_hits if recall_hits else 0.0

    print()
    for result in results:
        status = "HIT" if result["found"] else "MISS"
        page_note = f"page {result['found_on_page']}" if result["found"] else "not found"
        citation_note = "correct page" if result["citation_correct"] else "wrong/no page"
        print(f"{result['file']} {result['keywords']}: {status} ({page_note}, {citation_note})")
    print(f"\nRecall: {recall:.2f} ({recall_hits}/{total_requirements})")
    print(f"Citation accuracy (of found): {citation_accuracy:.2f} ({citation_hits}/{recall_hits})")
    print(f"Pass threshold: {PASS_THRESHOLD}")

    REPORT_PATH.write_text(
        json.dumps(
            {"recall": recall, "citation_accuracy": citation_accuracy, "results": results},
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Full report saved to {REPORT_PATH}")

    return 0 if recall >= PASS_THRESHOLD else 1


if __name__ == "__main__":
    raise SystemExit(main())
