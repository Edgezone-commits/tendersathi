-- Fix: track which tenders have had Scout extraction run on them, so the
-- daily cron's extraction step (ingest -> extract -> match -> notify) never
-- re-extracts an already-extracted tender. Same pattern as
-- matches.notified_at (20260102000000_add_matches_notified_at.sql).

alter table tenders add column if not exists extracted_at timestamptz;

create index if not exists tenders_extracted_at_idx on tenders (extracted_at);
