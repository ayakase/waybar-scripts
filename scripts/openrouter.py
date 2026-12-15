#!/usr/bin/env python3
"""OpenRouter credit/usage monitor for Waybar.

Reads the management key from the OPENROUTER_MANAGEMENT_KEY environment
variable (never hardcode it here). Prints Waybar JSON.

Endpoints:
  GET  /credits          -> data.total_credits, data.total_usage (lifetime)
  POST /analytics/query  -> day buckets; used for month-to-date and the
                            rolling 30-day window (both include today)
  GET  /activity         -> fallback: per-day rows, completed UTC days only

The analytics query is what the OpenRouter Activity dashboard uses, so the
numbers match the website. /activity lags one day (it only covers finished
UTC days), which is why it is only a fallback here.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

API_BASE = "https://openrouter.ai/api/v1"
TIMEOUT = 10
ICON = "󰚩"


def fallback(reason):
    """Compact output when the key is missing or something went wrong."""
    return {
        "text": f"{ICON} N/A",
        "tooltip": f"OpenRouter: {reason}",
        "class": "unavailable",
    }


def api_request(path, key, body=None):
    payload = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        API_BASE + path,
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "waybar-openrouter/1.0",
        },
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def fetch_credits(key):
    """Return (total_credits, total_usage) in USD (lifetime usage)."""
    payload = api_request("/credits", key) or {}
    data = payload.get("data") or {}
    total_credits = float(data.get("total_credits") or 0)
    total_usage = float(data.get("total_usage") or 0)
    return total_credits, total_usage


def usage_by_day(key, start, end):
    """Daily spend/requests between two timezone-aware datetimes.

    Returns {"YYYY-MM-DD": {"usage": float, "requests": int}}. The API
    buckets by UTC day, so the keys are UTC dates.
    """
    body = {
        "metrics": ["total_usage", "request_count"],
        "granularity": "day",
        "time_range": {
            "start": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }
    payload = api_request("/analytics/query", key, body) or {}
    rows = (payload.get("data") or {}).get("data") or []

    days = {}
    for row in rows:
        day = str(row.get("date__day") or "")[:10]
        if not day:
            continue
        acc = days.setdefault(day, {"usage": 0.0, "requests": 0})
        acc["usage"] += float(row.get("total_usage") or 0)
        acc["requests"] += int(row.get("request_count") or 0)
    return days


def month_to_date_from_activity(key):
    """Fallback: sum /activity rows for this UTC month (today is missing)."""
    month = datetime.now().strftime("%Y-%m")
    payload = api_request("/activity", key) or {}
    rows = payload.get("data") or []
    total = 0.0
    for row in rows:
        if not str(row.get("date", "")).startswith(month):
            continue
        try:
            total += float(row.get("usage") or 0)
        except (TypeError, ValueError):
            continue
    return total


def local_midnight(dt):
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def collect_stats(key):
    """Gather every number shown on the pill and in the tooltip."""
    now = datetime.now().astimezone()
    month_start = local_midnight(now).replace(day=1)
    start_30d = local_midnight(now) - timedelta(days=29)

    month_usage = sum(d["usage"] for d in usage_by_day(key, month_start, now).values())

    days_30d = usage_by_day(key, start_30d, now)
    usage_30d = sum(d["usage"] for d in days_30d.values())
    requests_30d = sum(d["requests"] for d in days_30d.values())

    # Last 7 UTC-day buckets, used for the burn-rate estimate.
    threshold = (now - timedelta(days=6)).astimezone(timezone.utc).strftime("%Y-%m-%d")
    usage_7d = sum(d["usage"] for day, d in days_30d.items() if day >= threshold)
    avg_7d = usage_7d / 7

    return {
        "month_usage": month_usage,
        "usage_30d": usage_30d,
        "requests_30d": requests_30d,
        "avg_7d": avg_7d,
        "updated": now.strftime("%H:%M"),
    }


def build_output(total_credits, total_usage, stats, stale=False):
    remaining = total_credits - total_usage
    percent_left = (remaining / total_credits * 100) if total_credits > 0 else 0

    text = f"{ICON} ${stats['month_usage']:.2f} | ${remaining:.2f} left"

    lines = ["OpenRouter"]
    if stale:
        lines.append(f"This month (through yesterday): ${stats['month_usage']:.2f}")
    else:
        lines.append(f"This month: ${stats['month_usage']:.2f}")
        lines.append(
            f"Last 30 days: ${stats['usage_30d']:.2f} "
            f"({stats['requests_30d']} requests)"
        )
    lines.append(f"Total spent: ${total_usage:.2f}")
    lines.append(
        f"Remaining: ${remaining:.2f} / ${total_credits:.2f} ({percent_left:.0f}%)"
    )
    if not stale and stats["avg_7d"] > 0.001:
        days_left = int(remaining / stats["avg_7d"])
        if days_left > 999:
            runway = "999+ days"
        elif days_left < 1:
            runway = "< 1 day"
        else:
            runway = f"~{days_left} days"
        lines.append(f"7-day avg: ${stats['avg_7d']:.2f}/day (est. {runway} left)")
    if stale:
        lines.append("Source: /activity (analytics failed, today excluded)")
    lines.append(f"Updated: {stats['updated']}")

    return {"text": text, "tooltip": "\n".join(lines)}


def main():
    key = os.environ.get("OPENROUTER_MANAGEMENT_KEY", "").strip()
    if not key:
        output = fallback("OPENROUTER_MANAGEMENT_KEY is not set")
    else:
        try:
            total_credits, total_usage = fetch_credits(key)
            try:
                stats = collect_stats(key)
                output = build_output(total_credits, total_usage, stats)
            except Exception:
                stats = {
                    "month_usage": month_to_date_from_activity(key),
                    "updated": datetime.now().strftime("%H:%M"),
                }
                output = build_output(total_credits, total_usage, stats, stale=True)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                output = fallback("invalid management key")
            else:
                output = fallback(f"API error HTTP {exc.code}")
        except Exception as exc:  # network, DNS, timeout, bad JSON...
            output = fallback(f"connection error ({type(exc).__name__})")

    sys.stdout.write(json.dumps(output, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
