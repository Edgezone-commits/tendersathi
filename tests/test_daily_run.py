"""Tests for the daily cron entry point, with every real client mocked out."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from tendersathi.daily_run import main


@patch("tendersathi.daily_run.run_notifier")
@patch("tendersathi.daily_run.get_email_client")
@patch("tendersathi.daily_run.run_matcher")
@patch("tendersathi.daily_run.get_llm_client")
@patch("tendersathi.daily_run.run_scout")
@patch("tendersathi.daily_run.run_ingestion")
@patch("tendersathi.daily_run.EmailInboxSource")
@patch("tendersathi.daily_run.get_supabase_client")
def test_main_runs_ingestion_then_scout_then_matcher_then_notifier_and_returns_zero(
    mock_get_supabase_client,
    mock_email_source_cls,
    mock_run_ingestion,
    mock_run_scout,
    mock_get_llm_client,
    mock_run_matcher,
    mock_get_email_client,
    mock_run_notifier,
):
    client = MagicMock()
    email_client = MagicMock()
    email_source = MagicMock()
    llm_client = MagicMock()
    mock_get_supabase_client.return_value = client
    mock_email_source_cls.return_value = email_source
    mock_get_llm_client.return_value = llm_client
    mock_get_email_client.return_value = email_client

    exit_code = main()

    assert exit_code == 0
    mock_run_ingestion.assert_called_once_with(client, email_source)
    mock_run_scout.assert_called_once_with(client, llm_client)
    mock_run_matcher.assert_called_once_with(client)
    mock_run_notifier.assert_called_once_with(client, email_client)


@patch("tendersathi.daily_run.run_notifier")
@patch("tendersathi.daily_run.get_email_client")
@patch("tendersathi.daily_run.run_matcher")
@patch("tendersathi.daily_run.get_llm_client")
@patch("tendersathi.daily_run.run_scout")
@patch("tendersathi.daily_run.run_ingestion")
@patch("tendersathi.daily_run.EmailInboxSource")
@patch("tendersathi.daily_run.get_supabase_client")
def test_main_returns_one_when_a_step_raises(
    mock_get_supabase_client,
    mock_email_source_cls,
    mock_run_ingestion,
    mock_run_scout,
    mock_get_llm_client,
    mock_run_matcher,
    mock_get_email_client,
    mock_run_notifier,
):
    mock_run_matcher.side_effect = RuntimeError("matcher blew up")

    exit_code = main()

    assert exit_code == 1
    mock_run_notifier.assert_not_called()


@patch("tendersathi.daily_run.run_notifier")
@patch("tendersathi.daily_run.get_email_client")
@patch("tendersathi.daily_run.run_matcher")
@patch("tendersathi.daily_run.get_llm_client")
@patch("tendersathi.daily_run.run_scout")
@patch("tendersathi.daily_run.run_ingestion")
@patch("tendersathi.daily_run.EmailInboxSource")
@patch("tendersathi.daily_run.get_supabase_client")
def test_main_returns_one_when_scout_raises_and_skips_later_steps(
    mock_get_supabase_client,
    mock_email_source_cls,
    mock_run_ingestion,
    mock_run_scout,
    mock_get_llm_client,
    mock_run_matcher,
    mock_get_email_client,
    mock_run_notifier,
):
    mock_run_scout.side_effect = RuntimeError("scout blew up")

    exit_code = main()

    assert exit_code == 1
    mock_run_matcher.assert_not_called()
    mock_run_notifier.assert_not_called()
