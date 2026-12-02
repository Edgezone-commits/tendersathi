# TenderSathi

## Problem

Nepali SMEs (contractors, IT firms, suppliers) miss relevant government tenders
published on bolpatra.gov.np and in newspaper notices, and waste hours reading
bid documents only to discover they are not eligible to bid at all.

## Solution

A multi-agent system with five stages:

1. **Scout agent** — ingests new tenders daily and extracts structured fields
   (title, procuring entity, category, district, estimated cost, deadline,
   eligibility requirements).
2. **Matcher agent** — scores each tender against a company profile (sector,
   annual turnover, past projects, licence class, districts).
3. **Eligibility agent** — reads the bid document and produces a checklist
   ("required / you have / missing"), with every claim citing a page number.
4. **Drafter agent** — prepares a document checklist and cover-letter draft.
   **Requires human approval before it is finalised.**
5. **Notifier** — sends a daily email digest of matched tenders (Gmail SMTP).

## Architecture

- **Orchestration**: LangGraph, using its checkpointing for durability and its
  `interrupt` mechanism for the human-approval step before the Drafter
  finalises anything.
- **LLM calls**: every agent calls the LLM abstraction in
  `src/tendersathi/llm/`, never a provider SDK directly. This is what lets us
  swap Groq for Gemini or Ollama with one environment variable
  (`LLM_PROVIDER`), and gives one place to add tracing and validation
  retries.
- **Structured outputs**: every LLM call returns a Pydantic v2 model, not raw
  text. `GroqClient.generate()` retries automatically if the model's JSON
  fails validation.
- **Storage**: Supabase Postgres, with pgvector for embeddings (used by the
  Matcher for semantic similarity between a company profile and a tender).
- **Tracing**: Langfuse wraps LLM calls so every prompt/response pair is
  inspectable — essential for explaining and debugging agent behaviour.
- **API**: FastAPI backend (deployed later to Render).
- **Frontend**: Next.js (deployed later to Vercel).
- **Scheduling**: GitHub Actions cron triggers the daily ingestion run.

## Tech stack (fixed — all free tier, do not substitute paid services)

- Python 3.11, dependency management via `uv`
- LangGraph for orchestration
- Groq (Llama 3.x / Qwen) as the default LLM provider, via the abstraction
  layer in `src/tendersathi/llm/`
- Pydantic v2 for all structured LLM outputs
- Supabase Postgres + pgvector
- FastAPI
- Next.js
- GitHub Actions (cron + CI)
- Langfuse for tracing
- pytest for tests and evals
- Docker / docker-compose for local dev

## Folder structure

```
src/tendersathi/
  agents/       # one module per agent (scout, matcher, eligibility, drafter)
  ingestion/    # scraping/parsing of bolpatra.gov.np and bid documents
  db/           # Supabase/Postgres access, pgvector queries
  llm/          # provider-agnostic LLM abstraction (base.py, groq_client.py, factory)
  api/          # FastAPI routes
  config.py     # the only module that reads os.environ directly
tests/          # mirrors the src/ layout, one test module per source module
data/samples/   # small sample tender/bid documents used in tests and evals
evals/          # offline evaluation scripts/datasets for agent quality
```

## Coding conventions

- Type hints on every function signature, including return types.
- A short docstring on every public function/class explaining *why*, not
  what the code already says.
- Small functions: if a function needs its own section comments, split it.
- No hardcoded secrets, URLs with embedded credentials, or API keys —
  everything comes from `.env` via `src/tendersathi/config.py`.
- Every LLM call goes through `tendersathi.llm.get_llm_client()` and returns
  a Pydantic model. Never call a provider SDK (`groq`, etc.) from agent code
  directly.
- Every LLM call is traced via Langfuse once Phase 7 wires it in — don't
  bypass the abstraction layer to avoid tracing.
- Prefer explicit, readable code over clever abstractions. You (the author)
  need to be able to explain every design decision in an interview, so
  boring and obvious beats elegant and opaque.

## Testing rules

- Every module under `src/tendersathi/` has a corresponding test module
  under `tests/`.
- Tests mock external services (Groq, Supabase, Gmail SMTP, HTTP fetches) —
  no test should make a real network call.
- Never mark a phase "done" with failing tests. Run `uv run pytest` and
  `uv run ruff check .` before moving to the next phase.

## Phase roadmap

- **Phase 0 — Project setup** (this phase): repo scaffold, tooling, LLM
  abstraction + Groq client, CI.
- **Phase 1 — Data ingestion**: fetch tender listings from bolpatra.gov.np
  and newspaper sources.
- **Phase 2 — Extraction agent**: turn raw listings/documents into
  structured tender records (the "Scout" agent).
- **Phase 3 — Matcher agent**: score tenders against a company profile.
- **Phase 4 — Eligibility agent**: checklist with page-number citations from
  the bid document.
- **Phase 5 — LangGraph orchestration**: wire the agents into a graph with
  checkpointing and a human-approval interrupt before the Drafter finalises
  output.
- **Phase 6 — Email notifier + GitHub Actions cron**: daily digest, daily
  scheduled run.
- **Phase 7 — Evals + Langfuse**: offline eval suite, tracing wired into
  every LLM call.
- **Phase 8 — FastAPI + Render deploy**: expose the system over HTTP
  (companies, tenders, matches, pipeline start/approval) and deploy it.
- **Phase 9 — Next.js frontend**: deployed to Vercel.
- **Phase 10 — MCP server + README + demo polish**.

## Current status / pending

- Phases 0-5 are code-complete and committed (Scout, Matcher, Eligibility,
  Drafter agents + LangGraph orchestration with a Postgres checkpointer and
  a human-approval interrupt). All tests pass, ruff is clean.
- **Verified**: the Postgres checkpointer (`tendersathi.orchestration.checkpointer`)
  connects successfully. `DATABASE_URL` in `.env` now uses Supabase's
  **connection pooler** (Transaction mode, `aws-0-ap-northeast-1.pooler.supabase.com:6543`,
  user `postgres.<project-ref>`) instead of the direct host, which resolved
  to an IPv6-only address and timed out from this machine's network. The
  smoke test (`uv run python -c "from tendersathi.orchestration.checkpointer
  import get_checkpointer; get_checkpointer().__enter__()"`) passes.
- **Phase 6 is code-complete and committed**: Notifier agent
  (`tendersathi.agents.notifier`) formats an email digest of unnotified
  matches (score >= 0.5) and marks them `notified_at` so they aren't resent;
  `tendersathi.daily_run` wires Matcher -> Notifier for the cron
  (`.github/workflows/daily-digest.yml`, 03:00 UTC daily +
  `workflow_dispatch`). Automated ingestion isn't wired into the cron yet --
  `BolpatraScraper` is still unimplemented (see its docstring), so the cron
  only re-scores/re-notifies tenders a human has already uploaded manually.
  Added a `matches.notified_at` column (migration
  `20260102000000_add_matches_notified_at.sql`).
- **Notifier channel switched from Telegram to Gmail SMTP** (user decision,
  after Phase 6 initially shipped with a Telegram bot): `EmailClient` in
  `tendersathi.agents.notifier` sends the digest via `smtplib`/`email`
  (stdlib only, no new dependency), authenticated with a Gmail **App
  Password** rather than the account's real password. Config/`.env.example`
  now have `GMAIL_ADDRESS`/`GMAIL_APP_PASSWORD`/`DIGEST_RECIPIENT_EMAIL`
  instead of the old `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` (removed, not
  deprecated-in-place). All tests pass (116), ruff is clean.
- **Needs real secrets before the cron can run for real**: `GMAIL_ADDRESS`/
  `GMAIL_APP_PASSWORD` (generate the app password at
  https://myaccount.google.com/apppasswords, requires 2-Step Verification)
  and the repo's GitHub Actions secrets (`SUPABASE_URL`, `SUPABASE_KEY`,
  `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `DIGEST_RECIPIENT_EMAIL`) haven't
  been set yet, and the `matches.notified_at` migration hasn't been applied
  to the live Supabase project.
- **Phase 7 is code-complete and committed**: `tendersathi.llm.tracing`
  wraps every LLM call in a Langfuse generation span (`get_llm_client()`
  now returns a `TracedLLMClient`, not the raw provider client -- updated
  the one test that asserted otherwise), recording prompt/output/model and
  marking the span `ERROR` on any exception. Credentials are read via
  `config.LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY`/`LANGFUSE_HOST`
  (already in `.env.example`) rather than Langfuse's own env fallback, same
  pattern as every other client in this codebase; a missing key just
  disables tracing rather than raising, so local dev without a Langfuse
  account is unaffected. Pinned `langfuse>=3.0.0` in `pyproject.toml` -- the
  code needs the v3+ OTEL-based API, which `>=2.53.0` would not have
  guaranteed. Added `evals/eval_scout.py` + `evals/datasets/
  scout_ground_truth.json`: a scored offline eval (distinct from the
  existing manual `run_scout_on_samples.py`) that runs Scout against the
  sample PDFs and grades title/procuring_entity/district/category against
  hand-verified ground truth (every keyword was confirmed by reading the
  samples' raw extracted text directly), exiting non-zero below a loose
  accuracy threshold. Matcher/Eligibility/Drafter evals are **not** built
  yet -- Matcher is deterministic and already covered by its unit tests;
  Eligibility/Drafter would need their own hand-verified ground truth,
  deferred for now. All tests pass (115), ruff is clean.
- **Needs a real Langfuse account before tracing does anything**: without
  `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` in `.env`, every LLM call
  still works but produces no trace (silently disabled, by design).
- **Phase 8 is code-complete and committed**: `tendersathi.api.app` exposes
  the pipeline over HTTP -- `/companies` (create/list/get), `/tenders`
  (list/get, `/tenders/{id}/matches`), and `/pipeline/runs` (start a tender
  through the LangGraph pipeline) /
  `/pipeline/runs/{thread_id}/decision` (submit the human-approval
  decision, resuming past the interrupt). The Supabase client and compiled
  graph are both built once in the app's `lifespan`, not per-request, same
  one-client-per-process pattern as `daily_run.py`. `/health` touches no
  dependency (what the host's health check hits). Routes are tested with
  `fastapi.testclient.TestClient` + `app.dependency_overrides` (never the
  real `lifespan` -- confirmed a plain `TestClient(app)` used outside a
  `with` block doesn't trigger it, so no test opens a real connection).
  **Deploying to Render, not Fly.io**: Fly's trial ended and it now
  requires a credit card to create an app, which violates this project's
  "no paid services" rule; Render's free web-service plan needs no card
  (750 free instance-hours/month, sleeps after 15 min idle, ~1 min cold
  start on the next request). Added `render.yaml` (a Blueprint -- push to
  GitHub, then on render.com: New -> Blueprint -> connect the repo).
  Secrets (`SUPABASE_URL`, `SUPABASE_KEY`, `DATABASE_URL`, `GROQ_API_KEY`,
  `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `DIGEST_RECIPIENT_EMAIL`,
  `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`) are `sync: false` in the
  blueprint -- entered in Render's dashboard, never committed.
  **Found and fixed a real bug while smoke-testing this phase**: the
  Postgres checkpointer (`tendersathi.orchestration.checkpointer`) used
  `PostgresSaver.from_conn_string`, which hardcodes `prepare_threshold=0`
  (prepare every statement). Supabase's transaction-mode pooler
  multiplexes clients onto shared backend connections and doesn't clear
  prepared-statement state between them, so a second process connecting
  (e.g. restarting the API, or the cron overlapping it) intermittently hit
  `psycopg.errors.DuplicatePreparedStatement`. Fixed by connecting
  directly with `prepare_threshold=None` (disables prepared statements
  outright -- not needed here, every checkpoint query runs once per
  request). Verified by starting the server three times in a row and by
  hitting `/companies`/`/tenders` against the live Supabase project. All
  tests pass (129), ruff is clean.
- **Deployed and verified live on Render**: https://tendersathi-vrro.onrender.com
  (Render assigned the `-vrro` suffix itself -- `render.yaml`'s plain
  `tendersathi` service name was already taken by an unrelated service, so
  don't assume the service name and the live subdomain match; always
  confirm the real URL from Render's dashboard, not from the name in
  `render.yaml`)
  (`/health`, `/tenders`, `/companies` all confirmed serving real Supabase
  data). Two deploy-time bugs found and fixed along the way:
  1. `render.yaml`'s `dockerCommand` was `sh -c "uv run uvicorn ... --port
     $PORT"` -- Render already runs `dockerCommand` through a shell itself
     (`$PORT` was already substituted by the time the error surfaced), so
     the extra `sh -c` wrapper made Docker try to exec the whole wrapped
     string as one literal filename (`sh: 1: uv run uvicorn ...: not
     found`). Fixed by dropping the wrapper -- just the bare command.
     Verified by building the Dockerfile locally and running the exact
     command through `sh -c` before pushing again.
  2. `DATABASE_URL` had a trailing newline from being pasted into Render's
     dashboard field (invisible in the UI), which turned the database name
     into `"postgres\n"` and failed with a confusing
     `psycopg.OperationalError`. Fixed in `config.get_env` -- it now
     `.strip()`s every env var it reads, not just this one, since the same
     paste artifact could hit any secret.
- **Phase 9 is code-complete and committed**: `frontend/` is a Next.js 14
  (App Router, TypeScript, Tailwind) app talking to the Phase 8 API via one
  typed client (`frontend/lib/api.ts`, mirrors `api/schemas.py`
  field-for-field) reading `NEXT_PUBLIC_API_URL`. Pages: `/` (dashboard),
  `/companies` (list + create), `/tenders` (list + status filter),
  `/tenders/[id]` (detail + matches, links into a pipeline run per match),
  `/pipeline/new` (start a run, then approve/reject the paused draft --
  `POST /pipeline/runs`, `POST /pipeline/runs/{thread_id}/decision`).
  `tsc --noEmit`, `next lint`, and `next build` all clean.
  **Backend change needed to support this**: the FastAPI app had no CORS
  middleware, so a browser on a different origin (the frontend's dev
  server, its Vercel deployment) would be blocked from calling it. Added
  `CORSMiddleware` in `api/app.py`, configured by a new
  `config.FRONTEND_ORIGINS` env var (comma-separated, defaults to `"*"`);
  `render.yaml` now sets it explicitly (not `sync: false`, since it isn't a
  secret) so it can be tightened to the real Vercel domain by committing a
  change to the repo rather than editing Render's dashboard.
  **Verified real integration, not just unit tests**: ran the backend and
  frontend dev servers locally, confirmed the CORS header on a live
  request, created a real company via `POST /companies`, and started a
  real pipeline run (`POST /pipeline/runs`) against an already-ingested
  tender -- the Eligibility + Drafter agents ran for real and returned a
  genuine draft checklist/cover letter in the exact shape `/pipeline/new`
  expects. Did **not** call `/decision` to simulate the human-approval
  step myself -- that would defeat the one thing this project's
  architecture exists to enforce; it's covered by `tests/api/test_pipeline.py`
  instead. No browser tool was available in this session, so the pages
  were checked via build/type/lint and the API contract, not by looking at
  them rendered.
- **Deployed and verified live on Vercel**: https://frontend-gray-eta-8ul9dxb0fb.vercel.app
  (project `edgezone-commits/frontend`, linked via `vercel link` + deployed
  with `vercel deploy --prod` from `frontend/` -- GitHub auto-deploy wasn't
  connected, since `vercel link`'s attempt to connect the GitHub repo
  failed silently; redeploy manually with the same command until that's
  revisited). `NEXT_PUBLIC_API_URL` is set as a Vercel production env var
  to `https://tendersathi-vrro.onrender.com`. **Found a real trap here**: new
  Vercel projects get a *second* alias, `<project>-<team>.vercel.app`
  (`frontend-edgezone-commits.vercel.app` here), that sits behind Vercel's
  own SSO wall (302 to `vercel.com/sso-api`) even when the project itself
  is public -- only the random-suffixed `<project>-<hash>.vercel.app`
  domain Vercel prints after deploy is the one real visitors should get.
  Verified by `curl -i` on both: the SSO one 302s, the hash one returns
  200 with real page content and `Access-Control-Allow-Origin` already
  present. `render.yaml`'s `FRONTEND_ORIGINS` now points at that hash
  domain specifically (was `"*"`) -- committed and pushed so Render picks
  it up on its next deploy.
- **Phase 10 (MCP server + README) is code-complete and committed**:
  `src/tendersathi/mcp/` exposes the pipeline as 7 MCP tools
  (`list_companies`, `create_company`, `list_tenders`, `get_tender`,
  `list_tender_matches`, `start_pipeline_run`, `submit_pipeline_decision`)
  for an MCP client like Claude Desktop, run with `uv run tendersathi-mcp`
  (new `[project.scripts]` entry). Deliberately **not** a third process
  that opens its own Supabase/checkpointer connection -- `mcp/client.py` is
  a thin `httpx` wrapper calling the already-deployed FastAPI backend
  (`API_BASE_URL`, defaults to `http://localhost:8000`), same reasoning as
  the frontend: one process (the API) owns that wiring. Added the `mcp`
  SDK dependency (`mcp>=2.3.0` -- its `FastMCP` class was renamed
  `MCPServer` in the 2.x line; mind that if following older MCP tutorials).
  Verified against the real live Render API, not just mocks: ran
  `client.list_companies()`/`list_tenders()` with `API_BASE_URL` pointed at
  `https://tendersathi-vrro.onrender.com` and got real data back; confirmed
  all 7 tools register via `mcp_server.list_tools()`; ran `uv run
  tendersathi-mcp` directly to confirm the console-script entry point
  starts clean over stdio. All tests pass (146), ruff is clean. Rewrote
  `README.md` as the actual demo-facing entry point (live links, the
  5-agent table, an ASCII architecture diagram, local setup, and the
  Claude Desktop MCP config snippet) -- CLAUDE.md remains the detailed,
  authoritative build log the README points to rather than duplicates.
  **Still open**: `BolpatraScraper` (Phase 1) is still unimplemented, so
  there's no fully-automated end-to-end run yet -- see README's Status
  section, which now says this explicitly instead of only CLAUDE.md.
- **Added `EmailInboxSource`** (`src/tendersathi/ingestion/sources.py`),
  wired into `daily_run.py` ahead of the Matcher: re-checked
  bolpatra.gov.np's robots.txt on 2026-12-02 (same result as the
  2026-11-24 check -- `/api` still disallowed, listing page still an empty
  JS shell), so `BolpatraScraper` stays unimplemented, but the manual-only
  gap is now narrower. `EmailInboxSource` logs into the same Gmail account
  the Notifier already sends from via IMAP (an App Password works for both
  SMTP and IMAP), finds unread emails with PDF attachments, saves them to a
  temp dir for that run, and marks them read. A human still has to notice a
  tender and forward it, but now from any phone rather than only via this
  machine's `ManualUploadSource` directory. Dedup is unaffected -- both
  sources still fingerprint from file bytes, so forwarding the same PDF
  twice (or uploading it manually after already emailing it) collapses to
  one row. Verified against the real Gmail account, not just mocks: ran
  `uv run python -m tendersathi.daily_run` and confirmed IMAP login
  succeeds (0 unread found, no auth error). All tests pass (150), ruff is
  clean.
