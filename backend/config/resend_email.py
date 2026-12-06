import json
import urllib.error
import urllib.request

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        api_key = getattr(settings, "RESEND_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("RESEND_API_KEY is not configured.")

        sent = 0

        for message in email_messages:
            recipients = message.recipients()
            if not recipients:
                continue

            payload = {
                "from": message.from_email,
                "to": recipients,
                "subject": message.subject,
                "text": message.body,
            }

            for content, content_type in getattr(message, "alternatives", []):
                if content_type == "text/html":
                    payload["html"] = content
                    break

            request = urllib.request.Request(
                "https://api.resend.com/emails",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "PyLearn/1.0",
                },
                method="POST",
            )

            try:
                with urllib.request.urlopen(request, timeout=15) as response:
                    if response.status not in (200, 201, 202):
                        raise RuntimeError("Resend rejected the email.")
            except urllib.error.HTTPError as error:
                raise RuntimeError(
                    f"Resend email delivery request failed (HTTP {error.code})."
                ) from error

            sent += 1

        return sent
