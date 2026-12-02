"""Thin HTTP client the MCP server (`tendersathi.mcp.server`) calls into.

Wraps the already-deployed FastAPI backend (`tendersathi.api`) over HTTP
rather than reopening a second Supabase/LangGraph-checkpointer connection
from this process -- the API already owns that wiring (`tendersathi.api.app`
lifespan), so this keeps exactly one place responsible for it.
"""

from __future__ import annotations

import httpx

from tendersathi import config


def _base_url() -> str:
    return config.API_BASE_URL


def list_companies() -> list[dict]:
    response = httpx.get(f"{_base_url()}/companies")
    response.raise_for_status()
    return response.json()


def create_company(
    name: str,
    sector: str | None,
    annual_turnover: float | None,
    licence_class: str | None,
    districts: list[str] | None,
) -> dict:
    body = {
        "name": name,
        "sector": sector,
        "annual_turnover": annual_turnover,
        "licence_class": licence_class,
        "districts": districts or [],
    }
    response = httpx.post(f"{_base_url()}/companies", json=body)
    response.raise_for_status()
    return response.json()


def list_tenders(status: str | None) -> list[dict]:
    params = {"status": status} if status else None
    response = httpx.get(f"{_base_url()}/tenders", params=params)
    response.raise_for_status()
    return response.json()


def get_tender(tender_id: str) -> dict:
    response = httpx.get(f"{_base_url()}/tenders/{tender_id}")
    response.raise_for_status()
    return response.json()


def list_tender_matches(tender_id: str) -> list[dict]:
    response = httpx.get(f"{_base_url()}/tenders/{tender_id}/matches")
    response.raise_for_status()
    return response.json()


def start_pipeline_run(tender_id: str, company_id: str) -> dict:
    response = httpx.post(
        f"{_base_url()}/pipeline/runs",
        json={"tender_id": tender_id, "company_id": company_id},
    )
    response.raise_for_status()
    return response.json()


def submit_pipeline_decision(thread_id: str, approved: bool) -> dict:
    response = httpx.post(
        f"{_base_url()}/pipeline/runs/{thread_id}/decision",
        json={"approved": approved},
    )
    response.raise_for_status()
    return response.json()
