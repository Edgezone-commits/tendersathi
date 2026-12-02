"""Scored offline eval for the Scout agent against `datasets/scout_ground_truth.json`.

Unlike `run_scout_on_samples.py` (a manual print-and-inspect tool), this
calls the real configured LLM and grades each extraction against a small
hand-verified ground truth (every keyword below was confirmed by reading
the sample PDFs' raw text directly, not guessed), so it can pass/fail in
one number instead of requiring a human to eyeball the output. It still
makes real network calls, so it's not run by `pytest`/CI -- run it by hand
after changing Scout's prompt or model.

Each of the four scored fields (title, procuring_entity, district,
category) is graded 1.0 if any of its expected keywords appears
case-insensitively in Scout's output, else 0.0; the reported accuracy is
the mean of all field scores across every sample. `PASS_THRESHOLD` is
deliberately loose -- this eval exists to catch a prompt/model regression
that tanks accuracy, not to demand perfection from a free-tier model.

Usage:
    uv run python evals/eval_scout.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from tendersathi import config
from tendersathi.agents.scout import extract_tender_with_retry
from tendersathi.ingestion.pdf_loader import load_pdf_pages
from tendersathi.llm import get_llm_client

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"
DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "scout_ground_truth.json"
REPORT_PATH = Path(__file__).resolve().parent / "scout_eval_report.json"
REPORT_MD_PATH = Path(__file__).resolve().parent / "scout_eval_report.md"

PASS_THRESHOLD = 0.75

SCORED_FIELDS = [
    ("title", "title_keywords"),
    ("procuring_entity", "procuring_entity_keywords"),
    ("district", "district_keywords"),
    ("category", "category_keywords"),
]


def _field_score(predicted: str | None, expected_keywords: list[str]) -> float:
    """1.0 if any expected keyword appears in the predicted value, else 0.0."""
    if predicted is None:
        return 0.0
    predicted_lower = predicted.lower()
    return 1.0 if any(keyword in predicted_lower for keyword in expected_keywords) else 0.0


def _write_markdown_report(results: list[dict], overall_accuracy: float) -> None:
    """Write a short human-readable summary alongside the existing JSON report."""
    lines = [
        "# Scout eval report",
        "",
        f"- Date: {datetime.now(UTC).date().isoformat()}",
        f"- Model: {config.GROQ_MODEL}",
        f"- Documents: {len(results)}",
        f"- Overall accuracy: {overall_accuracy:.2f} (pass threshold: {PASS_THRESHOLD})",
        "",
        "| File | " + " | ".join(name for name, _ in SCORED_FIELDS) + " | Case accuracy |",
        "|---|" + "---|" * (len(SCORED_FIELDS) + 1),
    ]
    for result in results:
        scores = " | ".join(f"{result['field_scores'][name]:.1f}" for name, _ in SCORED_FIELDS)
        lines.append(f"| {result['file']} | {scores} | {result['case_accuracy']:.2f} |")
    REPORT_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    llm_client = get_llm_client()
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    results = []
    for case in cases:
        path = SAMPLES_DIR / case["file"]
        print(f"Extracting {path.name} ...")
        pages = load_pdf_pages(path)
        tender = extract_tender_with_retry(llm_client, pages)

        field_scores = {
            field_name: _field_score(getattr(tender, field_name), case[keywords_key])
            for field_name, keywords_key in SCORED_FIELDS
        }
        results.append(
            {
                "file": case["file"],
                "predicted": tender.model_dump(mode="json"),
                "field_scores": field_scores,
                "case_accuracy": sum(field_scores.values()) / len(field_scores),
            }
        )

    all_field_scores = [score for result in results for score in result["field_scores"].values()]
    overall_accuracy = sum(all_field_scores) / len(all_field_scores)

    print()
    for result in results:
        print(f"{result['file']}: {result['case_accuracy']:.2f} {result['field_scores']}")
    print(f"\nOverall accuracy: {overall_accuracy:.2f} (pass threshold: {PASS_THRESHOLD})")

    REPORT_PATH.write_text(
        json.dumps({"overall_accuracy": overall_accuracy, "results": results}, indent=2),
        encoding="utf-8",
    )
    _write_markdown_report(results, overall_accuracy)
    print(f"Full report saved to {REPORT_PATH} and {REPORT_MD_PATH}")

    return 0 if overall_accuracy >= PASS_THRESHOLD else 1


if __name__ == "__main__":
    raise SystemExit(main())
