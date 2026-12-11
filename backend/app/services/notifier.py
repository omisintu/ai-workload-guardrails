"""
Async Slack notification service with Redis-based deduplication.
Prevents alert storms by deduplicating per alert type for 5 minutes.
"""

import asyncio
import hashlib
import json
from datetime import datetime, timedelta
from typing import Any, Dict, Literal

import httpx
from redis.asyncio import Redis

AlertType = Literal[
    "policy_violation",
    "budget_exceeded",
    "loop_circuit_breaker",
    "sts_denied",
    "sts_error",
]


class Notifier:
    """Async Slack notification service with 5-minute deduplication per alert type."""

    DEDUP_TTL = 300  # 5 minutes
    DEDUP_KEY_PREFIX = "alert_dedup"

    def __init__(self, slack_webhook_url: str | None, redis: Redis):
        self.slack_webhook_url = slack_webhook_url
        self.redis = redis

    async def send(
        self,
        alert_type: AlertType,
        title: str,
        message: str,
        severity: Literal["info", "warning", "error", "critical"],
        metadata: Dict[str, Any],
        skip_dedup: bool = False,
    ) -> bool:
        """
        Send Slack alert with optional deduplication.

        Args:
            alert_type: Alert category for deduplication
            title: Slack message title
            message: Slack message body
            severity: Alert level (affects color)
            metadata: Structured metadata fields
            skip_dedup: Bypass deduplication (for unique alerts)

        Returns:
            True if sent, False if deduplicated
        """
        if not self.slack_webhook_url:
            return False

        # Check deduplication
        if not skip_dedup:
            dedup_hash = await self._check_dedup(alert_type, title, metadata)
            if dedup_hash is None:
                return False  # Already sent in past 5 minutes
        else:
            dedup_hash = None

        # Build Slack payload
        color = self._severity_to_color(severity)
        payload = self._build_payload(title, message, color, metadata)

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(self.slack_webhook_url, json=payload)
                response.raise_for_status()

            # Set deduplication key after successful send
            if dedup_hash:
                await self.redis.setex(
                    f"{self.DEDUP_KEY_PREFIX}:{dedup_hash}",
                    self.DEDUP_TTL,
                    "1",
                )

            return True

        except (httpx.HTTPError, asyncio.TimeoutError, Exception) as e:
            # Log error but don't raise (non-critical path)
            print(f"Slack notification failed: {e}")
            return False

    async def _check_dedup(
        self, alert_type: AlertType, title: str, metadata: Dict[str, Any]
    ) -> str | None:
        """
        Check if alert already sent in past 5 minutes.

        Returns:
            Dedup hash if new alert, None if already sent
        """
        # Create deterministic hash from alert_type, title, and key metadata fields
        key_parts = [
            alert_type,
            title,
            metadata.get("tenant_id", ""),
            metadata.get("agent_id", ""),
        ]
        dedup_input = "|".join(str(p) for p in key_parts)
        dedup_hash = hashlib.sha256(dedup_input.encode()).hexdigest()[:16]

        # Check if exists in Redis
        dedup_key = f"{self.DEDUP_KEY_PREFIX}:{dedup_hash}"
        exists = await self.redis.exists(dedup_key)
        if exists:
            return None  # Already sent

        return dedup_hash

    def _severity_to_color(
        self, severity: Literal["info", "warning", "error", "critical"]
    ) -> str:
        """Map severity to Slack color."""
        return {
            "info": "#36a64f",  # Green
            "warning": "#ff9900",  # Orange
            "error": "#ff0000",  # Red
            "critical": "#8b0000",  # Dark red
        }.get(severity, "#808080")

    def _build_payload(
        self,
        title: str,
        message: str,
        color: str,
        metadata: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Build Slack message payload."""
        fields = []

        # Add structured metadata fields
        if metadata.get("tenant_id"):
            fields.append(
                {
                    "title": "Tenant ID",
                    "value": str(metadata["tenant_id"]),
                    "short": True,
                }
            )
        if metadata.get("agent_id"):
            fields.append(
                {
                    "title": "Agent ID",
                    "value": str(metadata["agent_id"])[:8] + "...",
                    "short": True,
                }
            )
        if metadata.get("session_id"):
            fields.append(
                {
                    "title": "Session ID",
                    "value": str(metadata["session_id"])[:8] + "...",
                    "short": True,
                }
            )
        if metadata.get("reason"):
            fields.append(
                {
                    "title": "Reason",
                    "value": str(metadata["reason"]),
                    "short": False,
                }
            )
        if metadata.get("details"):
            details_str = json.dumps(metadata["details"], indent=2)[:500]
            fields.append(
                {
                    "title": "Details",
                    "value": f"```{details_str}```",
                    "short": False,
                }
            )

        return {
            "attachments": [
                {
                    "color": color,
                    "title": title,
                    "text": message,
                    "fields": fields,
                    "footer": "AI Workload Guardrail",
                    "ts": int(datetime.utcnow().timestamp()),
                }
            ]
        }


async def send_slack_alert(
    alert_type: AlertType,
    title: str,
    message: str,
    severity: Literal["info", "warning", "error", "critical"],
    metadata: Dict[str, Any],
    notifier: Notifier,
    skip_dedup: bool = False,
) -> None:
    """
    Async helper to send Slack alert (can be used as background task).
    """
    try:
        await notifier.send(
            alert_type=alert_type,
            title=title,
            message=message,
            severity=severity,
            metadata=metadata,
            skip_dedup=skip_dedup,
        )
    except Exception as e:
        print(f"Alert notification error: {e}")
