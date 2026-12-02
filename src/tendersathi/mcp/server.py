"""MCP server exposing TenderSathi's pipeline as tools for an LLM client
(e.g. Claude Desktop), over stdio.

Each tool is a thin call into `tendersathi.mcp.client`, which hits the
already-deployed FastAPI backend -- see that module's docstring for why
this process doesn't open its own Supabase/checkpointer connection.

Run locally: `uv run tendersathi-mcp` (reads `API_BASE_URL` from `.env`,
same as every other client in this codebase -- see `tendersathi.config`).
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from tendersathi.mcp import client

mcp_server = MCPServer("tendersathi")


@mcp_server.tool()
def list_companies() -> list[dict]:
    """List all registered company profiles."""
    return client.list_companies()


@mcp_server.tool()
def create_company(
    name: str,
    sector: str | None = None,
    annual_turnover: float | None = None,
    licence_class: str | None = None,
    districts: list[str] | None = None,
) -> dict:
    """Register a new company profile for the Matcher agent to score tenders against."""
    return client.create_company(name, sector, annual_turnover, licence_class, districts)


@mcp_server.tool()
def list_tenders(status: str | None = None) -> list[dict]:
    """List ingested tenders, optionally filtered by status (e.g. "new", "matched")."""
    return client.list_tenders(status)


@mcp_server.tool()
def get_tender(tender_id: str) -> dict:
    """Get one tender's full details, including its eligibility requirements."""
    return client.get_tender(tender_id)


@mcp_server.tool()
def list_tender_matches(tender_id: str) -> list[dict]:
    """List the companies the Matcher agent scored against a given tender."""
    return client.list_tender_matches(tender_id)


@mcp_server.tool()
def start_pipeline_run(tender_id: str, company_id: str) -> dict:
    """Start the Eligibility + Drafter agents for a tender/company pair.

    Returns a paused run (status "pending_approval") with the draft document
    checklist and cover letter -- call `submit_pipeline_decision` with its
    `thread_id` to approve or reject before anything is finalised.
    """
    return client.start_pipeline_run(tender_id, company_id)


@mcp_server.tool()
def submit_pipeline_decision(thread_id: str, approved: bool) -> dict:
    """Approve or reject a paused pipeline run's draft, finalising it."""
    return client.submit_pipeline_decision(thread_id, approved)


def main() -> None:
    """Entry point for `uv run tendersathi-mcp` -- stdio, the transport Claude Desktop expects."""
    mcp_server.run()


if __name__ == "__main__":
    main()
