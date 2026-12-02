# TenderSathi

*"TenderSathi" = tender + sathi ("friend" in Nepali).*

A free-to-run, multi-agent AI system that helps Nepali SMEs (contractors, IT
firms, suppliers) find government tenders they're actually eligible to bid
on — instead of missing relevant tenders published on bolpatra.gov.np, or
losing hours reading a bid document only to discover they don't qualify.

[![CI](https://github.com/Edgezone-commits/tendersathi/actions/workflows/ci.yml/badge.svg)](https://github.com/Edgezone-commits/tendersathi/actions/workflows/ci.yml)

**Live:** [frontend](https://frontend-gray-eta-8ul9dxb0fb.vercel.app) ·
[API health check](https://tendersathi-vrro.onrender.com/health)
(Render's free tier sleeps after 15 min idle — the first request can take
~1 min to wake it up)

---

## Table of contents

- [How it works](#how-it-works)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Running it locally](#running-it-locally)
- [Using it from Claude Desktop (MCP)](#using-it-from-claude-desktop-mcp)
- [Status & known limitation](#status--known-limitation)
- [Design decisions worth knowing](#design-decisions-worth-knowing)

## How it works

Five agents, each a LangGraph node, each calling an LLM only through one
provider-agnostic abstraction (`src/tendersathi/llm/`) so the whole system
can swap Groq for Gemini or Ollama with a single environment variable:

| # | Agent | Does | Human in the loop |
|---|---|---|---|
| 1 | **Scout** | Ingests a tender listing/bid document (forwarded by email, or uploaded manually) and extracts structured fields: title, procuring entity, category, district, estimated cost, deadline, eligibility requirements | — |
| 2 | **Matcher** | Scores the tender against a company profile (sector, annual turnover, licence class, districts) | — |
| 3 | **Eligibility** | Reads the bid document and produces a requirement-by-requirement checklist ("required / you have / missing"), every claim citing the page number it came from | — |
| 4 | **Drafter** | Prepares a document checklist and a cover-letter draft | **Yes** — the graph pauses on a LangGraph `interrupt()` and will not finalise anything until a human approves or rejects it |
| 5 | **Notifier** | Emails a daily digest of newly matched tenders | — |

The human-approval gate on step 4 isn't a UI nicety — it's enforced at the
orchestration layer, so nothing the Drafter produces can reach a company as
a finished document without a person signing off on it first.

## Architecture

```
                 ┌─────────────────────┐        ┌──────────────────────┐
  tender PDF --->│  EmailInboxSource    │        │  ManualUploadSource   │
  (forwarded)    │  (IMAP, Gmail)       │        │  (local inbox dir)   │
                 └──────────┬───────────┘        └──────────┬───────────┘
                            └───────────────┬────────────────┘
                                             v
      ┌─────────┐     ┌─────────┐     ┌─────────────┐     ┌─────────┐     ┌────────────┐
      │  Scout  │ --> │ Matcher │ --> │ Eligibility  │ --> │ Drafter │ --> │  Notifier  │
      └─────────┘     └─────────┘     └─────────────┘     └────┬────┘     └────────────┘
            \____________________ LangGraph, Postgres-checkpointed __________/
                                              │
                                   (interrupt: human approval)
                                              │
                          ┌───────────────────┼───────────────────┐
                          v                                       v
                  FastAPI  (Render)  <────────────────>   MCP server (stdio)
                          │
                          v
                  Next.js  (Vercel)
```

- **Orchestration**: LangGraph, with a Postgres checkpointer for durability
  across process restarts (important since a GitHub Actions cron starts a
  fresh process every run) and `interrupt()` for the Drafter's
  human-approval gate.
- **LLM calls**: Groq (Llama 3.x / Qwen) by default, via
  `tendersathi.llm.get_llm_client()`. Every call returns a validated
  Pydantic v2 model, never raw text, and is traced through Langfuse.
- **Storage**: Supabase Postgres + pgvector.
- **API**: FastAPI, deployed on Render.
- **Frontend**: Next.js (App Router), deployed on Vercel.
- **MCP server**: exposes the same pipeline as tools for an MCP client
  (e.g. Claude Desktop) — see [Using it from Claude Desktop](#using-it-from-claude-desktop-mcp).
- **Scheduling**: a GitHub Actions cron ingests, re-scores, and emails the
  daily digest — fully automatically once a tender's PDF has reached the
  inbox (see [Status](#status--known-limitation)).

## Tech stack

Chosen to run entirely on free tiers — nothing here needs a credit card:

Python 3.11 (`uv`) · LangGraph · Groq (Llama 3.x / Qwen) · Pydantic v2 ·
Supabase Postgres + pgvector · FastAPI · Next.js 14 · GitHub Actions ·
Langfuse · pytest + ruff · Docker

## Project structure

```
src/tendersathi/
  agents/        # one module per agent: scout, matcher, eligibility, drafter, notifier
  ingestion/      # where raw tenders come from (email inbox, manual upload) + PDF loading
  orchestration/  # the LangGraph graph, checkpointer, human-approval interrupt
  db/             # Supabase/Postgres access
  llm/            # provider-agnostic LLM abstraction + Langfuse tracing
  api/             # FastAPI routes
  mcp/             # MCP server exposing the pipeline as tools
  config.py        # the only module that reads environment variables directly
frontend/          # Next.js app (companies, tenders, pipeline runs)
tests/              # mirrors the src/ layout, one test module per source module
evals/              # offline evaluation scripts/datasets for agent quality
data/samples/       # small sample tender/bid documents used in tests and evals
```

## Running it locally

```bash
uv sync --all-groups
cp .env.example .env   # fill in the keys described in .env.example
uv run pytest
uv run ruff check .

# API (http://localhost:8000)
uv run uvicorn tendersathi.api.app:app --reload

# Frontend (http://localhost:3000), in another terminal
cd frontend
cp .env.local.example .env.local
npm install
npm run dev

# Daily ingest + re-score + notify, run by hand instead of waiting for the cron
uv run python -m tendersathi.daily_run

# Seed demo data (two clearly-labelled demo companies + the sample tenders,
# extracted and scored) so the dashboard isn't empty on a fresh database
uv run python scripts/seed_demo.py
# uv run python scripts/seed_demo.py --reset   # removes only the demo companies
```

## Using it from Claude Desktop (MCP)

The MCP server (`src/tendersathi/mcp/`) wraps the same API as a set of
tools — `list_companies`, `create_company`, `list_tenders`, `get_tender`,
`list_tender_matches`, `start_pipeline_run`, `submit_pipeline_decision` —
so an MCP client can drive the whole pipeline conversationally, including
the human-approval step.

Add to Claude Desktop's `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "tendersathi": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/tendersathi", "tendersathi-mcp"],
      "env": {
        "API_BASE_URL": "https://tendersathi-vrro.onrender.com"
      }
    }
  }
}
```

(Omit `API_BASE_URL` to point it at a locally-running API instead.)

## Status & known limitation

All five agents, the LangGraph orchestration, the daily cron, the FastAPI
backend, the Next.js frontend, and the MCP server are built, tested, and
deployed live. One gap remains, by design rather than oversight:

**There's no automated scraper for bolpatra.gov.np itself.** Its
`robots.txt` disallows the `/api` paths its tender data actually loads
from, behind a JavaScript app with no static HTML to fall back on parsing
instead — scraping around that isn't something this project will do
quietly on a government site. So a human still has to notice a new tender,
but can get it into the system either way:

- **Forward the email with the tender PDF attached** to the project's
  Gmail address — the daily cron checks that inbox for unread mail with
  PDF attachments before it re-scores anything, so this works from a
  phone, no laptop required (`EmailInboxSource`).
- Save the PDF straight into the server's local inbox directory
  (`ManualUploadSource`), if you prefer that.

Either way, from there everything else — ingesting, re-scoring,
eligibility-checking, drafting, and notifying — runs automatically.

## Evaluation

Two offline eval scripts grade agent output against a small hand-built
ground truth (neither runs in CI -- both make real LLM calls, so run them
by hand after changing a prompt or model):

```bash
uv run python evals/eval_scout.py        # writes scout_eval_report.{json,md}
uv run python evals/eval_eligibility.py   # writes eligibility_eval_report.json
```

**Caveat up front:** this is a small sample (5 documents, 4 of them
medical-supply tenders from the same procuring entity) -- a useful
regression check against a prompt/model change, not a claim of general
accuracy across tender types. `eval_eligibility.py`'s ground truth
(`evals/datasets/eligibility_ground_truth.json`, 15 requirement/page pairs)
was checked against the actual stored page text for all 5 samples and is
marked `"verified": true`; any new entry added later starts `false` and
gets printed before scoring, so an unchecked citation can't quietly pass
as trustworthy.

Run on 2026-12-02 (model `openai/gpt-oss-120b`):

| Eval | Metric | Result | Pass threshold |
|---|---|---|---|
| Scout (`eval_scout.py`) | Overall field accuracy | 1.00 (20/20) | 0.75 |
| Eligibility (`eval_eligibility.py`) | Requirement recall | 1.00 (15/15) | 0.5 |
| Eligibility (`eval_eligibility.py`) | Citation accuracy (of found) | 0.87 (13/15) | -- |

The 2 citation misses were real: the agent found the right requirement
but cited the page next to the correct one, for two items in the same
document (`anti rabies vaccine.pdf`) -- a genuine, modest limitation this
eval exists to surface, not something papered over to report a clean 1.00.
Re-run both commands above after changing a prompt/model and compare.

## Design decisions worth knowing

A few choices that shaped the system, in case they're not obvious from the
code:

- **The human-approval interrupt is a separate graph node**, not logic
  inside the Drafter. LangGraph re-runs a node's code from the top on
  resume, so splitting them avoids re-running the (costly) drafting LLM
  call just to process an approval.
- **Matching is rules-only**, not embedding-based semantic similarity — a
  deliberate call, since Groq has no embeddings endpoint and pulling in a
  second provider just for that felt like the wrong trade for a free-tier
  project. Revisit if semantic matching is ever worth a new dependency.
- **Every LLM call goes through one abstraction layer** and comes back as
  a validated Pydantic model, never raw text — this is what lets the whole
  system swap providers with one environment variable, and gives one place
  to add tracing/retries without touching agent code.
- **The MCP server and the frontend are both thin clients of the same
  FastAPI backend**, not separate processes with their own database
  connections — one process owns the Supabase/checkpointer wiring, so
  there's exactly one place that logic needs to be correct.
- **`companies.profile_embedding` (a `vector(1536)` column) is unused
  on purpose, not dead schema** — it's reserved for a future
  embedding-based semantic match between a company profile and a tender
  (see the rules-only Matcher decision above). Left in place rather than
  dropped: an unused nullable column costs nothing, and dropping it now
  would just mean re-adding and re-backfilling it later.
