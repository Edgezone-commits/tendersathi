"""Tests for the MCP server's HTTP client -- checks each function builds the
right request against `config.API_BASE_URL` and returns the parsed JSON body.
No test makes a real network call: `httpx.get`/`httpx.post` are mocked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx
import pytest

from tendersathi.mcp import client


def _mock_response(json_body):
    response = MagicMock()
    response.json.return_value = json_body
    return response


@patch("tendersathi.mcp.client.httpx.get")
def test_list_companies_gets_companies_endpoint(mock_get):
    mock_get.return_value = _mock_response([{"id": "c1", "name": "Acme"}])

    result = client.list_companies()

    assert result == [{"id": "c1", "name": "Acme"}]
    mock_get.assert_called_once_with("http://localhost:8000/companies")


@patch("tendersathi.mcp.client.httpx.post")
def test_create_company_posts_body(mock_post):
    mock_post.return_value = _mock_response({"id": "c1", "name": "Acme"})

    result = client.create_company("Acme", "construction", 1000.0, "Class A", ["Kathmandu"])

    assert result == {"id": "c1", "name": "Acme"}
    mock_post.assert_called_once_with(
        "http://localhost:8000/companies",
        json={
            "name": "Acme",
            "sector": "construction",
            "annual_turnover": 1000.0,
            "licence_class": "Class A",
            "districts": ["Kathmandu"],
        },
    )


@patch("tendersathi.mcp.client.httpx.get")
def test_list_tenders_passes_status_filter(mock_get):
    mock_get.return_value = _mock_response([])

    client.list_tenders("new")

    mock_get.assert_called_once_with(
        "http://localhost:8000/tenders", params={"status": "new"}
    )


@patch("tendersathi.mcp.client.httpx.get")
def test_list_tenders_omits_params_when_status_is_none(mock_get):
    mock_get.return_value = _mock_response([])

    client.list_tenders(None)

    mock_get.assert_called_once_with("http://localhost:8000/tenders", params=None)


@patch("tendersathi.mcp.client.httpx.get")
def test_get_tender_hits_tender_by_id(mock_get):
    mock_get.return_value = _mock_response({"id": "t1"})

    result = client.get_tender("t1")

    assert result == {"id": "t1"}
    mock_get.assert_called_once_with("http://localhost:8000/tenders/t1")


@patch("tendersathi.mcp.client.httpx.get")
def test_list_tender_matches_hits_matches_endpoint(mock_get):
    mock_get.return_value = _mock_response([{"id": "m1"}])

    result = client.list_tender_matches("t1")

    assert result == [{"id": "m1"}]
    mock_get.assert_called_once_with("http://localhost:8000/tenders/t1/matches")


@patch("tendersathi.mcp.client.httpx.post")
def test_start_pipeline_run_posts_tender_and_company(mock_post):
    mock_post.return_value = _mock_response({"thread_id": "th1", "status": "pending_approval"})

    result = client.start_pipeline_run("t1", "c1")

    assert result == {"thread_id": "th1", "status": "pending_approval"}
    mock_post.assert_called_once_with(
        "http://localhost:8000/pipeline/runs",
        json={"tender_id": "t1", "company_id": "c1"},
    )


@patch("tendersathi.mcp.client.httpx.post")
def test_submit_pipeline_decision_posts_approval(mock_post):
    mock_post.return_value = _mock_response({"thread_id": "th1", "status": "completed"})

    result = client.submit_pipeline_decision("th1", True)

    assert result == {"thread_id": "th1", "status": "completed"}
    mock_post.assert_called_once_with(
        "http://localhost:8000/pipeline/runs/th1/decision",
        json={"approved": True},
    )


@patch("tendersathi.mcp.client.httpx.get")
def test_raises_for_an_error_response(mock_get):
    response = _mock_response({"detail": "Not Found"})
    response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "404", request=MagicMock(), response=MagicMock()
    )
    mock_get.return_value = response

    with pytest.raises(httpx.HTTPStatusError):
        client.get_tender("missing")
