# TenderSathi

A free-to-run, multi-agent AI system that helps Nepali SMEs find government
tenders on bolpatra.gov.np they're actually eligible to bid on, instead of
losing hours reading bid documents only to find out they aren't.

**Live:** [frontend](https://frontend-gray-eta-8ul9dxb0fb.vercel.app) ·
[API](https://tendersathi-vrro.onrender.com/health) (Render's free tier
sleeps after 15 min idle -- the first request can take ~1 min to wake it up)

See [CLAUDE.md](./CLAUDE.md) for the full architecture, coding conventions,
and a detailed phase-by-phase build log.

## How it works

Five agents, each a LangGraph node, each calling an LLM only through one
provider-agnostic abstraction (`src/tendersathi/llm/`) so the whole system
can swap Groq for Gemini/Ollama with one environment variable:

| Agent | Does | Human in the loop |
|---|---|---|
| **Scout** | Ingests a tender listing/bid document, extracts structured fields (title, procuring entity, category, district, cost, deadline, eligibility requirements) | - |
| **Matcher** | Scores the tender against a company profile (sector, turnover, licence class, districts) | - |
| **Eligibility** | Reads the bid document, produces a requirement-by-requirement checklist with page-number citations | - |
| **Drafter** | Prepares a document checklist and cover-letter draft | **Yes** -- the graph pauses on a LangGraph `interrupt()` and will not finalise anything until a human approves or rejects it |
| **Notifier** | Emails a daily digest of matched tenders | - |

## Architecture

- **Orchestration**: LangGraph, with a Postgres checkpointer for durability
  and `interrupt()` for the Drafter's human-approval gate.
- **LLM calls**: Groq (Llama 3.x / Qwen) by default, via
  `tendersathi.llm.get_llm_client()` -- every call returns a validated
  Pydantic v2 model, never raw text, and is traced through Langfuse.
- **Storage**: Supabase Postgres + pgvector.
- **API**: FastAPI, deployed on Render.
- **Frontend**: Next.js (App Router), deployed on Vercel.
- **MCP server**: exposes the same pipeline as tools for an MCP client
  (e.g. Claude Desktop) -- see [Using it from Claude Desktop](#using-it-from-claude-desktop).
- **Scheduling**: a GitHub Actions cron re-scores and emails the daily digest.

```
bolpatra.gov.np / bid docs
        |
        v
   [ Scout ] -> [ Matcher ] -> [ Eligibility ] -> [ Drafter ] -> (human approval) -> [ Notifier ]
        \_______________________ LangGraph, Postgres-checkpointed ______________________/
                                          |
                      FastAPI (Render)  <-+->  MCP server (stdio)
                                          |
                                   Next.js (Vercel)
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
```

## Using it from Claude Desktop

The MCP server (`src/tendersathi/mcp/`) wraps the same API as a set of
tools -- `list_companies`, `create_company`, `list_tenders`, `get_tender`,
`list_tender_matches`, `start_pipeline_run`, `submit_pipeline_decision` --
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

## Status

Phases 0-9 are complete and deployed; Phase 10 (this README + the MCP
server) is in progress. See CLAUDE.md's "Current status / pending" section
for the authoritative, continuously-updated detail -- including the one
automated piece still missing: `BolpatraScraper` (Phase 1) isn't
implemented yet, so the daily cron currently re-scores/re-notifies tenders
a human has uploaded manually rather than scraping new ones itself.
