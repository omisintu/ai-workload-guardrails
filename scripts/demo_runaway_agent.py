#!/usr/bin/env python3
"""
Demo: AI Workload Guardrail Loop Detection & Circuit Breaker

This script demonstrates how the guardrail detects and blocks runaway agents:
1. Simulates an agent making identical requests repeatedly
2. Shows circuit breaker triggering after max_iterations or max_repeats
3. Displays the progression of budget reservations and loop detection
4. Mimics the behavior of an agent stuck in an infinite loop
"""

import asyncio
import json
import sys
from dataclasses import dataclass
from typing import Optional
from datetime import datetime

# Configure these for your deployment
GATEWAY_URL = "http://localhost:8000"  # or your ALB DNS name
GATEWAY_API_KEY = "demo-gateway-key-12345"
TENANT_ID = "demo-tenant"
AGENT_ID = "runaway-agent"
SESSION_ID = "demo-session-001"

# Payload that will be repeated (simulating infinite loop)
IDENTICAL_REQUEST = {
    "model": "gpt-4",
    "messages": [
        {"role": "user", "content": "What is 2+2?"}
    ],
    "max_tokens": 50,
}


@dataclass
class RequestAttempt:
    """Track each request attempt and its result"""
    attempt_num: int
    timestamp: str
    status: str  # "ALLOWED", "BLOCKED", "SHADOW_VIOLATION"
    reason: str
    cost_usd: Optional[float] = None
    tokens_used: Optional[int] = None


async def make_guardrail_request(attempt_num: int) -> RequestAttempt:
    """
    Make a single request through the guardrail gateway.
    Returns attempt details for logging.
    """
    try:
        import httpx
    except ImportError:
        print("❌ httpx not installed. Install with: pip install httpx")
        sys.exit(1)

    headers = {
        "Authorization": f"Bearer {GATEWAY_API_KEY}",
        "X-Tenant-ID": TENANT_ID,
        "X-Agent-ID": AGENT_ID,
        "X-Session-ID": SESSION_ID,
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.post(
                f"{GATEWAY_URL}/v1/chat/completions",
                json=IDENTICAL_REQUEST,
                headers=headers,
            )

            timestamp = datetime.now().isoformat()

            # Parse response
            if response.status_code == 200:
                # Success - request was allowed
                try:
                    body = response.json()
                    # Extract token usage from response
                    usage = body.get("usage", {})
                    return RequestAttempt(
                        attempt_num=attempt_num,
                        timestamp=timestamp,
                        status="ALLOWED",
                        reason="Request processed",
                        tokens_used=usage.get("total_tokens", 0),
                        cost_usd=0.001,  # Approximate cost (varies by model)
                    )
                except Exception as e:
                    return RequestAttempt(
                        attempt_num=attempt_num,
                        timestamp=timestamp,
                        status="ALLOWED",
                        reason="Request processed",
                        cost_usd=0.001,
                    )

            elif response.status_code == 429:
                # Rate limit / Budget exceeded
                try:
                    error = response.json()
                    return RequestAttempt(
                        attempt_num=attempt_num,
                        timestamp=timestamp,
                        status="BLOCKED",
                        reason=error.get("detail", "Budget limit exceeded"),
                    )
                except:
                    return RequestAttempt(
                        attempt_num=attempt_num,
                        timestamp=timestamp,
                        status="BLOCKED",
                        reason="Budget limit exceeded (429)",
                    )

            elif response.status_code == 403:
                # Policy violation / Loop circuit breaker tripped
                try:
                    error = response.json()
                    reason = error.get("detail", "Circuit breaker tripped")
                except:
                    reason = "Circuit breaker tripped (403)"

                return RequestAttempt(
                    attempt_num=attempt_num,
                    timestamp=timestamp,
                    status="BLOCKED",
                    reason=reason,
                )

            elif response.status_code == 418:
                # Shadow violation (allowed but logged)
                try:
                    error = response.json()
                    return RequestAttempt(
                        attempt_num=attempt_num,
                        timestamp=timestamp,
                        status="SHADOW_VIOLATION",
                        reason=error.get("detail", "Shadow mode violation"),
                    )
                except:
                    return RequestAttempt(
                        attempt_num=attempt_num,
                        timestamp=timestamp,
                        status="SHADOW_VIOLATION",
                        reason="Shadow mode violation",
                    )

            else:
                return RequestAttempt(
                    attempt_num=attempt_num,
                    timestamp=timestamp,
                    status="ERROR",
                    reason=f"HTTP {response.status_code}: {response.text[:100]}",
                )

        except httpx.ConnectError:
            return RequestAttempt(
                attempt_num=attempt_num,
                timestamp=datetime.now().isoformat(),
                status="ERROR",
                reason=f"Connection failed. Is gateway running at {GATEWAY_URL}?",
            )
        except Exception as e:
            return RequestAttempt(
                attempt_num=attempt_num,
                timestamp=datetime.now().isoformat(),
                status="ERROR",
                reason=f"Request failed: {str(e)}",
            )


async def run_demo():
    """
    Run the runaway loop demo.
    Makes identical requests in rapid succession to trigger loop detection.
    """
    print("=" * 70)
    print("🚨 AI WORKLOAD GUARDRAIL - RUNAWAY LOOP DETECTION DEMO")
    print("=" * 70)
    print()
    print(f"📋 Configuration:")
    print(f"   Gateway URL:  {GATEWAY_URL}")
    print(f"   Tenant ID:    {TENANT_ID}")
    print(f"   Agent ID:     {AGENT_ID}")
    print(f"   Session ID:   {SESSION_ID}")
    print(f"   Policy:       max_iterations=5, max_repeats=3")
    print()
    print("🔄 Making identical requests to trigger loop detection...")
    print()

    attempts = []
    max_attempts = 10

    for attempt_num in range(1, max_attempts + 1):
        result = await make_guardrail_request(attempt_num)
        attempts.append(result)

        # Print result
        status_emoji = {
            "ALLOWED": "✅",
            "BLOCKED": "🛑",
            "SHADOW_VIOLATION": "⚠️",
            "ERROR": "❌",
        }.get(result.status, "❓")

        print(
            f"{status_emoji} Attempt {attempt_num:2d} [{result.timestamp}] "
            f"{result.status:17s} | {result.reason}"
        )

        # Stop if circuit breaker tripped
        if result.status == "BLOCKED" and "circuit" in result.reason.lower():
            print()
            print("🎯 Circuit breaker successfully tripped!")
            print("   Runaway agent blocked from making further requests.")
            break

        # Small delay between requests to simulate realistic load
        await asyncio.sleep(0.5)

    # Summary
    print()
    print("=" * 70)
    print("📊 DEMO SUMMARY")
    print("=" * 70)

    allowed = sum(1 for a in attempts if a.status == "ALLOWED")
    blocked = sum(1 for a in attempts if a.status == "BLOCKED")
    shadow_violations = sum(1 for a in attempts if a.status == "SHADOW_VIOLATION")
    errors = sum(1 for a in attempts if a.status == "ERROR")

    print(f"Total Attempts:        {len(attempts)}")
    print(f"✅ Allowed:            {allowed}")
    print(f"🛑 Blocked:            {blocked}")
    print(f"⚠️  Shadow Violations:  {shadow_violations}")
    print(f"❌ Errors:             {errors}")
    print()

    if blocked > 0:
        print("✨ Success! The guardrail detected the runaway loop and blocked it.")
        print()
        print("   The circuit breaker activated after detecting:")
        print("   - Identical requests repeated beyond max_repeats (3)")
        print("   - Total session iterations exceeding max_iterations (5)")
        print()
        print("   This demonstrates how the guardrail protects against:")
        print("   • Infinite loops in agent workflows")
        print("   • Runaway LLM calls")
        print("   • Budget exhaustion from stuck agents")
    else:
        print("⚠️  Circuit breaker did not activate.")
        print("   Check that the guardrail policy is configured with:")
        print("   - enforcement_mode: 'enforce'")
        print("   - max_iterations: 5")
        print("   - max_identical_calls: 3")
        print()
        print(f"   Or increase max_attempts in this script beyond {max_attempts}")

    print()
    print("=" * 70)


if __name__ == "__main__":
    try:
        asyncio.run(run_demo())
    except KeyboardInterrupt:
        print("\n\n⏹️  Demo interrupted by user.")
        sys.exit(0)
