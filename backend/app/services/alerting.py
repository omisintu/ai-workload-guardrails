from datetime import datetime
from typing import Any

import httpx

from app.core.config import get_settings


async def send_slack_alert(
    tenant_id: str,
    agent_id: str,
    session_id: str,
    event_type: str,
    details: dict[str, Any],
) -> None:
    """Send async Slack notification. If no webhook configured, silently skip."""
    settings = get_settings()
    if not settings.slack_webhook_url:
        return

    message = {
        "text": f"🚨 Guardrail Alert: {event_type}",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*{event_type}*\n"
                    f"Tenant: `{tenant_id}`\n"
                    f"Agent: `{agent_id}`\n"
                    f"Session: `{session_id}`\n"
                    f"Timestamp: {datetime.utcnow().isoformat()}Z",
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "```\n" + "\n".join(f"{k}: {v}" for k, v in details.items()) + "\n```",
                },
            },
        ],
    }

    async with httpx.AsyncClient() as client:
        try:
            await client.post(settings.slack_webhook_url, json=message, timeout=5.0)
        except Exception:
            pass
