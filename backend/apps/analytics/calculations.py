"""Pure-Python analytics date boundaries, derived metric formulas, and safe CSV serialization.

Zero Django ORM imports so pure-Python stdlib tests can verify timezone boundaries,
zero-denominator safety, formula documentation, and CSV injection neutralization directly.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
import io
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apps.analytics.constants import (
    AnalyticsDatePreset,
    DEFAULT_ANALYTICS_PRESET,
    MAX_CUSTOM_RANGE_DAYS,
    VALID_DATE_PRESETS,
)


class AnalyticsValidationError(ValueError):
    """Structured validation error for analytics filters and date ranges."""

    def __init__(self, message: str, *, code: str = "invalid_analytics_query"):
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass(frozen=True)
class ResolvedDateRange:
    preset: str
    timezone_name: str
    start_local_date: date
    end_local_date: date  # inclusive local calendar date
    start_utc: datetime  # inclusive UTC instant
    end_utc: datetime  # exclusive UTC instant (start of day after end_local_date in user's tz)
    day_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "preset": self.preset,
            "timezone": self.timezone_name,
            "date_from": self.start_local_date.isoformat(),
            "date_to": self.end_local_date.isoformat(),
            "start_utc": self.start_utc.isoformat(),
            "end_utc": self.end_utc.isoformat(),
            "day_count": self.day_count,
        }


def resolve_timezone(timezone_name: str | None) -> tuple[str, ZoneInfo]:
    tz_label = (timezone_name or "UTC").strip() or "UTC"
    try:
        return tz_label, ZoneInfo(tz_label)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise AnalyticsValidationError(
            f"Unsupported IANA timezone '{tz_label}'.",
            code="invalid_timezone",
        ) from exc


def _parse_iso_date(raw: str | None, field_name: str) -> date:
    if not raw or not isinstance(raw, str):
        raise AnalyticsValidationError(
            f"{field_name} is required in YYYY-MM-DD format for custom ranges.",
            code="invalid_date_range",
        )
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise AnalyticsValidationError(
            f"{field_name} must be a valid YYYY-MM-DD calendar date.",
            code="invalid_date_range",
        ) from exc


def resolve_date_range(
    *,
    preset: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    timezone_name: str | None = "UTC",
    now_utc: datetime | None = None,
) -> ResolvedDateRange:
    """Resolve user-timezone calendar boundaries into exact [start_utc, end_utc) UTC instants."""
    tz_label, tz = resolve_timezone(timezone_name)
    now = now_utc or datetime.now(dt_timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt_timezone.utc)
    local_today = now.astimezone(tz).date()

    chosen_preset = (preset or DEFAULT_ANALYTICS_PRESET).strip().lower()
    if chosen_preset not in VALID_DATE_PRESETS:
        raise AnalyticsValidationError(
            f"Unsupported date preset '{chosen_preset}'. Allowed: {', '.join(sorted(VALID_DATE_PRESETS))}.",
            code="invalid_date_preset",
        )

    if chosen_preset == AnalyticsDatePreset.LAST_7_DAYS.value:
        start_local = local_today - timedelta(days=6)
        end_local = local_today
    elif chosen_preset == AnalyticsDatePreset.LAST_30_DAYS.value:
        start_local = local_today - timedelta(days=29)
        end_local = local_today
    elif chosen_preset == AnalyticsDatePreset.LAST_90_DAYS.value:
        start_local = local_today - timedelta(days=89)
        end_local = local_today
    elif chosen_preset == AnalyticsDatePreset.THIS_MONTH.value:
        start_local = local_today.replace(day=1)
        end_local = local_today
    elif chosen_preset == AnalyticsDatePreset.PREVIOUS_MONTH.value:
        first_this_month = local_today.replace(day=1)
        end_local = first_this_month - timedelta(days=1)
        start_local = end_local.replace(day=1)
    else:
        start_local = _parse_iso_date(date_from, "date_from")
        end_local = _parse_iso_date(date_to, "date_to")
        if start_local > end_local:
            raise AnalyticsValidationError(
                "date_from cannot be after date_to.",
                code="invalid_date_range",
            )
        if end_local > local_today + timedelta(days=1):
            raise AnalyticsValidationError(
                "date_to cannot be in the far future.",
                code="invalid_date_range",
            )

    day_count = (end_local - start_local).days + 1
    if day_count > MAX_CUSTOM_RANGE_DAYS:
        raise AnalyticsValidationError(
            f"Date range cannot exceed {MAX_CUSTOM_RANGE_DAYS} days.",
            code="date_range_too_large",
        )

    start_local_dt = datetime.combine(start_local, time.min, tzinfo=tz)
    end_exclusive_local_dt = datetime.combine(end_local + timedelta(days=1), time.min, tzinfo=tz)

    return ResolvedDateRange(
        preset=chosen_preset,
        timezone_name=tz_label,
        start_local_date=start_local,
        end_local_date=end_local,
        start_utc=start_local_dt.astimezone(dt_timezone.utc),
        end_utc=end_exclusive_local_dt.astimezone(dt_timezone.utc),
        day_count=day_count,
    )


def compute_rate(numerator: int | float, denominator: int | float, *, decimals: int = 1) -> float | None:
    """Compute a percentage safely, returning None (never NaN/ZeroDivisionError) when denominator <= 0."""
    if denominator is None or denominator <= 0:
        return None
    pct = (float(numerator) / float(denominator)) * 100.0
    return round(pct, decimals)


def build_metric_definitions() -> dict[str, str]:
    """Documented formulas for every derived Phase 19 analytics metric."""
    return {
        "followup_completion_rate": (
            "completed_followups / eligible_followups * 100, where eligible_followups excludes "
            "cancelled follow-ups. Returns null when eligible_followups is 0."
        ),
        "scheduled_email_success_rate": (
            "scheduled_sent / (scheduled_sent + scheduled_failed) * 100 across finalized "
            "scheduled deliveries in the selected period. Returns null when denominator is 0."
        ),
        "ai_request_success_rate": (
            "successful_ai_requests / total_ai_requests * 100 in the selected period. "
            "Returns null when total_ai_requests is 0."
        ),
        "gmail_send_acceptance_rate": (
            "gmail_accepted_sends / (gmail_accepted_sends + gmail_failed_sends) * 100. "
            "Counts Gmail API acceptances only; never counts drafts or scheduled emails as sent."
        ),
        "automation_success_rate": (
            "succeeded_executions / (succeeded_executions + failed_executions) * 100. "
            "Returns null when denominator is 0."
        ),
    }


def build_daily_series_skeleton(date_range: ResolvedDateRange) -> list[str]:
    """Return ordered YYYY-MM-DD local date keys covering the selected range."""
    days: list[str] = []
    cursor = date_range.start_local_date
    while cursor <= date_range.end_local_date:
        days.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return days


_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection and strip control characters."""
    if value is None:
        return ""
    text = str(value).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def render_analytics_csv(
    *,
    date_range: ResolvedDateRange,
    summary_rows: list[tuple[str, str, Any]],
    daily_rows: list[dict[str, Any]],
) -> str:
    """Serialize user analytics summary and daily breakdown into formula-safe CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["MailGenius AI Personal Analytics Export"])
    writer.writerow(["Date Range", f"{date_range.start_local_date.isoformat()} to {date_range.end_local_date.isoformat()}"])
    writer.writerow(["Timezone", sanitize_csv_cell(date_range.timezone_name)])
    writer.writerow(["Preset", sanitize_csv_cell(date_range.preset)])
    writer.writerow([])

    writer.writerow(["Section", "Metric", "Value"])
    for section, metric, val in summary_rows:
        writer.writerow([sanitize_csv_cell(section), sanitize_csv_cell(metric), sanitize_csv_cell(val)])

    writer.writerow([])
    writer.writerow(
        [
            "Date",
            "Emails Generated",
            "Emails Accepted by Gmail",
            "Failed Sends",
            "Scheduled Emails Created",
            "AI Requests",
            "Automation Executions",
        ]
    )
    for row in daily_rows:
        writer.writerow(
            [
                sanitize_csv_cell(row.get("date", "")),
                sanitize_csv_cell(row.get("emails_generated", 0)),
                sanitize_csv_cell(row.get("emails_sent", 0)),
                sanitize_csv_cell(row.get("failed_sends", 0)),
                sanitize_csv_cell(row.get("scheduled_created", 0)),
                sanitize_csv_cell(row.get("ai_requests", 0)),
                sanitize_csv_cell(row.get("automation_executions", 0)),
            ]
        )
    return buf.getvalue()
