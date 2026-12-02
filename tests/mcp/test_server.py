"""Tests for the MCP server's tools.

Each tool is a thin pass-through to `tendersathi.mcp.client` (tested on its
own in `test_client.py`), so these tests only check that each tool calls
the right client function with the right arguments and returns its result
unchanged -- same style as `tests/api/test_pipeline.py` for the HTTP routes.
"""

from __future__ import annotations

from unittest.mock import patch

from tendersathi.mcp import server


@patch("tendersathi.mcp.server.client.list_companies")
def test_list_companies_delegates_to_client(mock_list):
    mock_list.return_value = [{"id": "c1"}]

    assert server.list_companies() == [{"id": "c1"}]
    mock_list.assert_called_once_with()


@patch("tendersathi.mcp.server.client.create_company")
def test_create_company_delegates_to_client(mock_create):
    mock_create.return_value = {"id": "c1"}

    result = server.create_company("Acme", "construction", 1000.0, "Class A", ["Kathmandu"])

    assert result == {"id": "c1"}
    mock_create.assert_called_once_with("Acme", "construction", 1000.0, "Class A", ["Kathmandu"])


@patch("tendersathi.mcp.server.client.list_tenders")
def test_list_tenders_delegates_to_client(mock_list):
    mock_list.return_value = [{"id": "t1"}]

    result = server.list_tenders("new")

    assert result == [{"id": "t1"}]
    mock_list.assert_called_once_with("new")


@patch("tendersathi.mcp.server.client.get_tender")
def test_get_tender_delegates_to_client(mock_get):
    mock_get.return_value = {"id": "t1"}

    assert server.get_tender("t1") == {"id": "t1"}
    mock_get.assert_called_once_with("t1")


@patch("tendersathi.mcp.server.client.list_tender_matches")
def test_list_tender_matches_delegates_to_client(mock_list):
    mock_list.return_value = [{"id": "m1"}]

    assert server.list_tender_matches("t1") == [{"id": "m1"}]
    mock_list.assert_called_once_with("t1")


@patch("tendersathi.mcp.server.client.start_pipeline_run")
def test_start_pipeline_run_delegates_to_client(mock_start):
    mock_start.return_value = {"thread_id": "th1", "status": "pending_approval"}

    result = server.start_pipeline_run("t1", "c1")

    assert result == {"thread_id": "th1", "status": "pending_approval"}
    mock_start.assert_called_once_with("t1", "c1")


@patch("tendersathi.mcp.server.client.submit_pipeline_decision")
def test_submit_pipeline_decision_delegates_to_client(mock_submit):
    mock_submit.return_value = {"thread_id": "th1", "status": "completed"}

    result = server.submit_pipeline_decision("th1", True)

    assert result == {"thread_id": "th1", "status": "completed"}
    mock_submit.assert_called_once_with("th1", True)
