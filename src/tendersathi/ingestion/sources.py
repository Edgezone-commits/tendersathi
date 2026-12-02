"""Where raw tenders come from before the Scout agent (Phase 2) reads them.

Every source produces the same `RawTenderUpload` shape, so the ingestion
pipeline and the db layer never need to know whether a tender arrived via
manual upload or (later) an automated scraper.
"""

from __future__ import annotations

import email as email_module
import imaplib
import logging
import uuid
from dataclasses import dataclass
from email.message import Message
from pathlib import Path
from typing import Protocol

from tendersathi.ingestion.dedup import compute_fingerprint
from tendersathi.ingestion.pdf_loader import PdfPage, load_pdf_pages

logger = logging.getLogger(__name__)

MANUAL_UPLOAD_SOURCE = "manual_upload"
EMAIL_INBOX_SOURCE = "email_inbox"
BOLPATRA_SOURCE = "bolpatra"

GMAIL_IMAP_HOST = "imap.gmail.com"
GMAIL_IMAP_PORT = 993


@dataclass(frozen=True)
class RawTenderUpload:
    """A tender document plus just enough metadata to store and dedup it."""

    source: str
    file_path: Path
    external_reference: str | None
    title_hint: str | None
    source_url: str | None
    pages: list[PdfPage]
    fingerprint: str


class TenderSource(Protocol):
    """Anything that can produce new `RawTenderUpload` records for ingestion."""

    def fetch_new(self) -> list[RawTenderUpload]: ...


class ManualUploadSource:
    """Loads tenders a human has saved locally into an inbox directory.

    This is the only working source right now. See `BolpatraScraper` below for
    why an automated scraper isn't built yet, and for the interface it should
    implement when one is added.
    """

    def __init__(self, inbox_dir: Path) -> None:
        self.inbox_dir = inbox_dir

    def fetch_new(self) -> list[RawTenderUpload]:
        """Load every PDF in the inbox directory, skipping any that fail to load.

        A single bad file (e.g. a scanned page needing OCR that isn't
        available) shouldn't abort ingestion for every other tender in the
        batch, so a load failure is logged and skipped rather than raised.
        """
        uploads: list[RawTenderUpload] = []
        for path in sorted(self.inbox_dir.glob("*.pdf")):
            try:
                uploads.append(self.load_file(path))
            except Exception:
                logger.warning("Skipping %s: failed to load", path, exc_info=True)
        return uploads

    def load_file(
        self,
        file_path: Path,
        *,
        title_hint: str | None = None,
        source_url: str | None = None,
        external_reference: str | None = None,
    ) -> RawTenderUpload:
        """Load one PDF and fingerprint it from the file's own bytes."""
        pages = load_pdf_pages(file_path)
        fingerprint = compute_fingerprint(
            source=MANUAL_UPLOAD_SOURCE,
            external_reference=external_reference,
            file_bytes=file_path.read_bytes(),
        )
        return RawTenderUpload(
            source=MANUAL_UPLOAD_SOURCE,
            file_path=file_path,
            external_reference=external_reference,
            title_hint=title_hint or file_path.stem,
            source_url=source_url,
            pages=pages,
            fingerprint=fingerprint,
        )


class EmailInboxSource:
    """Lets someone forward a tender PDF by email instead of saving it to
    this machine's `ManualUploadSource` directory.

    `BolpatraScraper` below can't be built (the real tender data loads from
    `/api` paths its robots.txt disallows, behind a JS app with no static
    HTML to fall back on), so a human still has to notice a tender and bring
    it into the system -- this just lets them do that from their phone, by
    forwarding the PDF to a Gmail inbox, instead of needing to be at this
    specific computer with the inbox directory on it.

    Reuses the same Gmail account the Notifier already sends from
    (`GMAIL_ADDRESS`/`GMAIL_APP_PASSWORD` -- an App Password works for IMAP
    login too, not just SMTP) rather than asking for a second account.
    """

    def __init__(self, address: str, app_password: str, download_dir: Path) -> None:
        self.address = address
        self.app_password = app_password
        self.download_dir = download_dir
        self.download_dir.mkdir(parents=True, exist_ok=True)

    def fetch_new(self) -> list[RawTenderUpload]:
        """Download every PDF attached to an unread inbox email, skipping failures.

        Marks each email read once processed so a re-run doesn't resend the
        same attachment -- file-content fingerprinting downstream is the
        real dedup safety net, this just avoids repeat work.
        """
        uploads: list[RawTenderUpload] = []
        with imaplib.IMAP4_SSL(GMAIL_IMAP_HOST, GMAIL_IMAP_PORT) as imap:
            imap.login(self.address, self.app_password)
            imap.select("INBOX")
            status, data = imap.search(None, "UNSEEN")
            if status != "OK":
                return uploads
            for message_id in data[0].split():
                try:
                    uploads.extend(self._process_message(imap, message_id))
                except Exception:
                    logger.warning(
                        "Skipping email %s: failed to process", message_id, exc_info=True
                    )
        return uploads

    def _process_message(
        self, imap: imaplib.IMAP4_SSL, message_id: bytes
    ) -> list[RawTenderUpload]:
        status, data = imap.fetch(message_id, "(RFC822)")
        if status != "OK" or not data or not data[0]:
            return []
        message: Message = email_module.message_from_bytes(data[0][1])
        subject = message.get("Subject") or ""
        uploads = [
            upload
            for part in message.walk()
            if (upload := self._save_attachment(part, subject)) is not None
        ]
        imap.store(message_id, "+FLAGS", "\\Seen")
        return uploads

    def _save_attachment(self, part: Message, subject: str) -> RawTenderUpload | None:
        filename = part.get_filename()
        if not filename or not filename.lower().endswith(".pdf"):
            return None
        payload = part.get_payload(decode=True)
        if not payload:
            return None

        file_path = self.download_dir / f"{uuid.uuid4().hex}_{filename}"
        file_path.write_bytes(payload)
        pages = load_pdf_pages(file_path)
        fingerprint = compute_fingerprint(source=EMAIL_INBOX_SOURCE, file_bytes=payload)
        return RawTenderUpload(
            source=EMAIL_INBOX_SOURCE,
            file_path=file_path,
            external_reference=None,
            title_hint=subject or filename,
            source_url=None,
            pages=pages,
            fingerprint=fingerprint,
        )


class BolpatraScraper:
    """Not implemented. Checked on 2026-11-24, re-checked 2026-12-02 (same
    result both times), before writing any scraping code:

    - `robots.txt` (https://www.bolpatra.gov.np/robots.txt) does not block
      crawling in general, but disallows `/api`, `/dashboard`, `/auth`,
      `/login`, `/register`, `/account`, `/oidc`, `/workspace`, `/custody`,
      `/internal`, `/procurement-`.
    - The site itself is a client-rendered single-page app: a plain fetch of
      the listing page returns ~36 bytes of text and no server-rendered
      tender data. The tender search/listing data is therefore almost
      certainly loaded via calls into `/api`, which robots.txt disallows.

    Per CLAUDE.md's instruction, that combination (disallowed data path, no
    static HTML to parse) means: don't build an HTTP scraper against this
    site. `ManualUploadSource` and `EmailInboxSource` are the supported
    paths until this changes -- a human still has to notice the tender, but
    either can get its PDF into the system.

    If a scraper is added later, it should implement `fetch_new()` with the
    same signature as `ManualUploadSource` (see `TenderSource`), and would
    need a headless browser (Playwright) plus an explicit decision about any
    CAPTCHA — both out of scope for this free-tier phase.
    """

    def fetch_new(self) -> list[RawTenderUpload]:
        """Always raises; see the class docstring for why."""
        raise NotImplementedError(
            "bolpatra.gov.np's tender data loads from API paths its robots.txt "
            "disallows scraping, behind a JS single-page app with no static "
            "HTML to parse. Use ManualUploadSource instead."
        )
