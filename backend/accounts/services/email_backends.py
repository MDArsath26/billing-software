import logging
from typing import Iterable

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


class ResendDeliveryError(Exception):
    """Raised when Resend HTTPS API rejects or fails to accept an email message."""

    def __init__(self, message: str, *, status_code: int | None = None, error_name: str = ""):
        self.status_code = status_code
        self.error_name = error_name
        super().__init__(message)


class ResendEmailBackend(BaseEmailBackend):
    """Django EmailBackend sending transactional email via Resend's HTTPS API."""

    def __init__(
        self,
        api_key: str | None = None,
        api_url: str | None = None,
        timeout: int | float | None = None,
        fail_silently: bool = False,
        **kwargs,
    ):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.api_key = (
            api_key if api_key is not None else getattr(settings, "RESEND_API_KEY", "") or ""
        ).strip()
        self.api_url = (
            api_url
            if api_url is not None
            else getattr(settings, "RESEND_API_URL", "https://api.resend.com/emails")
            or "https://api.resend.com/emails"
        ).strip()
        raw_timeout = (
            timeout if timeout is not None else getattr(settings, "EMAIL_TIMEOUT", 10)
        )
        try:
            self.timeout = max(1, int(raw_timeout))
        except (TypeError, ValueError):
            self.timeout = 10

    def _build_payload(self, email_message) -> dict:
        from_email = (
            (getattr(email_message, "from_email", "") or "").strip()
            or (getattr(settings, "DEFAULT_FROM_EMAIL", "") or "").strip()
        )
        to_list = [addr.strip() for addr in (getattr(email_message, "to", None) or []) if addr and addr.strip()]
        payload = {
            "from": from_email,
            "to": to_list,
            "subject": getattr(email_message, "subject", "") or "",
        }
        body_text = getattr(email_message, "body", "") or ""
        if body_text:
            payload["text"] = body_text

        for content, mimetype in getattr(email_message, "alternatives", None) or []:
            if mimetype == "text/html" and content:
                payload["html"] = content
                break

        cc_list = [addr.strip() for addr in (getattr(email_message, "cc", None) or []) if addr and addr.strip()]
        bcc_list = [addr.strip() for addr in (getattr(email_message, "bcc", None) or []) if addr and addr.strip()]
        reply_to_list = [
            addr.strip() for addr in (getattr(email_message, "reply_to", None) or []) if addr and addr.strip()
        ]
        if cc_list:
            payload["cc"] = cc_list
        if bcc_list:
            payload["bcc"] = bcc_list
        if reply_to_list:
            payload["reply_to"] = reply_to_list
        return payload

    def _send_single(self, email_message) -> bool:
        if not self.api_key:
            raise ResendDeliveryError(
                "Resend API key is not configured.",
                status_code=None,
                error_name="missing_api_key",
            )

        payload = self._build_payload(email_message)
        if not payload["from"] or not payload["to"]:
            raise ResendDeliveryError(
                "Email sender and at least one recipient are required.",
                status_code=None,
                error_name="invalid_envelope",
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Kanakku-Backend/1.0",
        }
        try:
            resp = requests.post(
                self.api_url,
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise ResendDeliveryError(
                f"Resend network request failed ({type(exc).__name__}).",
                status_code=None,
                error_name=type(exc).__name__,
            ) from exc

        if resp.status_code not in (200, 201):
            error_name = ""
            try:
                err_data = resp.json()
                if isinstance(err_data, dict):
                    error_name = str(err_data.get("name") or "")[:64]
            except ValueError:
                error_name = ""
            raise ResendDeliveryError(
                f"Resend API rejected email (status={resp.status_code}, error={error_name or 'unknown'}).",
                status_code=resp.status_code,
                error_name=error_name,
            )
        return True

    def send_messages(self, email_messages: Iterable) -> int:
        messages = list(email_messages or [])
        if not messages:
            return 0
        sent_count = 0
        for msg in messages:
            try:
                if self._send_single(msg):
                    sent_count += 1
            except Exception as exc:
                logger.error(
                    "Resend delivery error (exc=%s, status_code=%s, error=%s)",
                    type(exc).__name__,
                    getattr(exc, "status_code", None),
                    getattr(exc, "error_name", ""),
                )
                if not self.fail_silently:
                    raise
        return sent_count
