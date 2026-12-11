"""Brevo transactional email adapter (server-side only)."""

from __future__ import annotations

import httpx

from backend.modules.notifications.ports.email import EmailPort, EmailSendRequest, EmailSendResult


class BrevoEmailAdapter(EmailPort):
    """Sends transactional emails via Brevo REST API v3."""

    def __init__(
        self,
        *,
        api_key: str | None,
        sender_email: str,
        sender_name: str,
        base_url: str = "https://api.brevo.com/v3",
        timeout_seconds: float = 10.0,
    ) -> None:
        self._api_key = api_key
        self._sender_email = sender_email
        self._sender_name = sender_name
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def send_email(self, request: EmailSendRequest) -> EmailSendResult:
        """Send email via Brevo; fail explicitly if API key is missing or provider errors."""
        if not self._api_key:
            return EmailSendResult(
                accepted=False,
                provider="brevo",
                error_message="Brevo API key is not configured.",
            )

        payload = {
            "sender": {"email": self._sender_email, "name": self._sender_name},
            "to": [{"email": request.recipient_email, "name": request.recipient_name}],
            "subject": request.subject,
            "htmlContent": request.html_body,
            "textContent": request.text_body,
        }
        headers = {
            "api-key": self._api_key,
            "accept": "application/json",
            "content-type": "application/json",
        }
        try:
            with httpx.Client(timeout=self._timeout_seconds) as client:
                response = client.post(
                    f"{self._base_url}/smtp/email",
                    json=payload,
                    headers=headers,
                )
            if 200 <= response.status_code < 300:
                data = response.json() if response.content else {}
                return EmailSendResult(
                    accepted=True,
                    provider="brevo",
                    provider_message_id=str(data.get("messageId")) if data.get("messageId") else None,
                )
            return EmailSendResult(
                accepted=False,
                provider="brevo",
                error_message=f"Brevo returned HTTP {response.status_code}.",
            )
        except httpx.HTTPError as exc:
            return EmailSendResult(
                accepted=False,
                provider="brevo",
                error_message=f"Brevo transport error: {type(exc).__name__}.",
            )
