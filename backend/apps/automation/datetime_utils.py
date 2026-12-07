"""Pure-Python timezone & DST-safe datetime validation utilities for Phase 18.

Uses stdlib `zoneinfo.ZoneInfo` exclusively so spring-forward gaps (nonexistent local times)
and fall-back folds (ambiguous local times) are detected accurately and rejected with clear,
actionable guidance rather than silently shifted.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apps.automation.constants import FollowUpStatus
from apps.automation.exceptions import (
    DSTAmbiguousTimeError,
    DSTNonexistentTimeError,
    ScheduleValidationError,
    TimezoneValidationError,
)

UTC = dt_timezone.utc
DEFAULT_MIN_LEAD_SECONDS = 60
DEFAULT_MAX_HORIZON_DAYS = 365


@dataclass(frozen=True)
class ResolvedSchedule:
    """Validated UTC schedule plus original IANA timezone and formatted local label."""

    utc_datetime: datetime
    timezone_name: str
    local_iso: str
    local_label: str
    utc_offset_label: str
    dst_fold: int


def validate_iana_timezone(tz_name: str | None) -> tuple[str, ZoneInfo]:
    """Validate an IANA timezone name (e.g. 'Asia/Kolkata', 'America/New_York', 'UTC')."""
    if not isinstance(tz_name, str) or not tz_name.strip():
        raise TimezoneValidationError(
            "Please select a valid IANA timezone (for example, 'Asia/Kolkata' or 'America/New_York').",
            field_errors={"timezone": ["Timezone is required."]},
        )
    cleaned = tz_name.strip()
    if len(cleaned) > 64 or any(ch in cleaned for ch in ("\r", "\n", "\x00", "..", "\\")):
        raise TimezoneValidationError(
            "Invalid timezone format.",
            field_errors={"timezone": ["Invalid IANA timezone identifier."]},
        )
    try:
        zone = ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise TimezoneValidationError(
            f"Unknown IANA timezone '{cleaned}'. Choose a standard timezone such as 'UTC', 'Asia/Kolkata', or 'America/New_York'.",
            field_errors={"timezone": [f"Unknown timezone '{cleaned}'."]},
        ) from exc
    return cleaned, zone


def format_utc_offset(offset: timedelta | None) -> str:
    """Format a UTC offset timedelta as 'UTC+05:30' or 'UTC-04:00'."""
    if offset is None:
        return "UTC+00:00"
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    abs_minutes = abs(total_minutes)
    hours, minutes = divmod(abs_minutes, 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def format_utc_in_timezone(dt_utc: datetime, tz_name: str) -> dict:
    """Return consistent UTC and localized display representations for an aware UTC datetime."""
    cleaned_tz, zone = validate_iana_timezone(tz_name)
    aware_utc = dt_utc if dt_utc.tzinfo is not None else dt_utc.replace(tzinfo=UTC)
    aware_utc = aware_utc.astimezone(UTC)
    local_dt = aware_utc.astimezone(zone)
    offset_label = format_utc_offset(local_dt.utcoffset())
    tz_abbr = local_dt.tzname() or offset_label
    local_label = f"{local_dt.strftime('%Y-%m-%d %H:%M')} ({cleaned_tz}, {tz_abbr} / {offset_label})"
    return {
        "utc_iso": aware_utc.isoformat(),
        "timezone": cleaned_tz,
        "local_iso": local_dt.isoformat(),
        "local_date": local_dt.strftime("%Y-%m-%d"),
        "local_time": local_dt.strftime("%H:%M"),
        "local_label": local_label,
        "utc_offset_label": offset_label,
        "tz_abbreviation": tz_abbr,
    }


def _check_future_bounds(
    utc_dt: datetime,
    *,
    now_utc: datetime,
    min_lead_seconds: int,
    max_horizon_days: int,
    field_name: str = "scheduled_for",
) -> None:
    if utc_dt <= now_utc:
        raise ScheduleValidationError(
            "Scheduled time must be strictly in the future.",
            code="schedule_in_past",
            field_errors={field_name: ["Choose a date and time strictly in the future."]},
        )
    lead = (utc_dt - now_utc).total_seconds()
    if lead < min_lead_seconds:
        raise ScheduleValidationError(
            f"Scheduled time must be at least {min_lead_seconds} seconds from now.",
            code="schedule_too_soon",
            field_errors={
                field_name: [
                    f"Choose a time at least {max(1, min_lead_seconds // 60)} minute(s) from now."
                ]
            },
        )
    max_dt = now_utc + timedelta(days=max_horizon_days)
    if utc_dt > max_dt:
        raise ScheduleValidationError(
            f"Scheduled time cannot be more than {max_horizon_days} days in the future.",
            code="schedule_too_far",
            field_errors={
                field_name: [
                    f"Choose a date within the next {max_horizon_days} days."
                ]
            },
        )


def parse_local_datetime_strict(
    local_date: str,
    local_time: str,
    tz_name: str,
    *,
    dst_fold: int | None = None,
) -> ResolvedSchedule:
    """Convert a local YYYY-MM-DD + HH:MM[:SS] wall-clock time to UTC with strict DST detection.

    - Spring-forward nonexistent gap (e.g. America/New_York 2026-03-08 02:30):
      Raises DSTNonexistentTimeError with suggested valid times before and after the gap.
    - Fall-back ambiguous fold (e.g. America/New_York 2026-11-01 01:30):
      If `dst_fold` is None, raises DSTAmbiguousTimeError containing both UTC candidate offsets
      so the caller/UI can ask the user to explicitly choose `dst_fold=0` (earlier) or `1` (later).
    """
    cleaned_tz, zone = validate_iana_timezone(tz_name)

    if not isinstance(local_date, str) or not isinstance(local_time, str):
        raise ScheduleValidationError(
            "Both local date (YYYY-MM-DD) and local time (HH:MM) are required.",
            field_errors={"local_date": ["Required."], "local_time": ["Required."]},
        )

    try:
        parsed_date = date.fromisoformat(local_date.strip())
    except ValueError as exc:
        raise ScheduleValidationError(
            "Invalid date format. Expected YYYY-MM-DD.",
            field_errors={"local_date": ["Use YYYY-MM-DD format."]},
        ) from exc

    time_str = local_time.strip()
    if len(time_str) == 5:
        time_str = f"{time_str}:00"
    try:
        parsed_time = time.fromisoformat(time_str)
    except ValueError as exc:
        raise ScheduleValidationError(
            "Invalid time format. Expected HH:MM or HH:MM:SS.",
            field_errors={"local_time": ["Use 24-hour HH:MM format."]},
        ) from exc

    # Strip microseconds for clean user-facing wall-clock schedules
    naive = datetime.combine(parsed_date, parsed_time.replace(microsecond=0))

    dt_fold_0 = naive.replace(tzinfo=zone, fold=0)
    dt_fold_1 = naive.replace(tzinfo=zone, fold=1)

    utc_0 = dt_fold_0.astimezone(UTC)
    utc_1 = dt_fold_1.astimezone(UTC)

    round_trip_0 = utc_0.astimezone(zone).replace(tzinfo=None)
    round_trip_1 = utc_1.astimezone(zone).replace(tzinfo=None)

    # 1. Detect spring-forward DST gap (nonexistent wall-clock time)
    if round_trip_0 != naive and round_trip_1 != naive:
        after_gap = utc_0.astimezone(zone)
        before_gap = (utc_0 - timedelta(minutes=1)).astimezone(zone)
        raise DSTNonexistentTimeError(
            (
                f"The local time {naive.strftime('%Y-%m-%d %H:%M')} does not exist in "
                f"{cleaned_tz} because clocks spring forward for Daylight Saving Time. "
                f"Choose {after_gap.strftime('%H:%M')} or a different time."
            ),
            field_errors={
                "local_time": [
                    f"Does not exist in {cleaned_tz} (DST spring-forward gap). "
                    f"Try {after_gap.strftime('%H:%M')}."
                ]
            },
            extra={
                "timezone": cleaned_tz,
                "requested_local": naive.strftime("%Y-%m-%d %H:%M"),
                "suggested_before_gap": before_gap.strftime("%Y-%m-%d %H:%M"),
                "suggested_after_gap": after_gap.strftime("%Y-%m-%d %H:%M"),
            },
        )

    # 2. Detect fall-back DST fold (ambiguous wall-clock time occurring twice)
    is_ambiguous = utc_0 != utc_1 and round_trip_0 == naive and round_trip_1 == naive
    if is_ambiguous:
        option_0 = {
            "dst_fold": 0,
            "label": (
                f"First occurrence: {dt_fold_0.strftime('%Y-%m-%d %H:%M')} "
                f"{dt_fold_0.tzname() or ''} ({format_utc_offset(dt_fold_0.utcoffset())})"
            ).strip(),
            "utc_iso": utc_0.isoformat(),
            "utc_offset": format_utc_offset(dt_fold_0.utcoffset()),
        }
        option_1 = {
            "dst_fold": 1,
            "label": (
                f"Second occurrence: {dt_fold_1.strftime('%Y-%m-%d %H:%M')} "
                f"{dt_fold_1.tzname() or ''} ({format_utc_offset(dt_fold_1.utcoffset())})"
            ).strip(),
            "utc_iso": utc_1.isoformat(),
            "utc_offset": format_utc_offset(dt_fold_1.utcoffset()),
        }
        if dst_fold not in (0, 1):
            raise DSTAmbiguousTimeError(
                (
                    f"The local time {naive.strftime('%Y-%m-%d %H:%M')} occurs twice in "
                    f"{cleaned_tz} due to the Daylight Saving Time fall-back transition. "
                    "Please choose whether you mean the first (earlier) or second (later) occurrence."
                ),
                field_errors={
                    "dst_fold": [
                        "Select either the first occurrence (dst_fold=0) or second occurrence (dst_fold=1)."
                    ]
                },
                extra={
                    "timezone": cleaned_tz,
                    "requested_local": naive.strftime("%Y-%m-%d %H:%M"),
                    "candidates": [option_0, option_1],
                },
            )
        chosen_local = dt_fold_0 if dst_fold == 0 else dt_fold_1
        chosen_utc = utc_0 if dst_fold == 0 else utc_1
        resolved_fold = dst_fold
    else:
        chosen_local = dt_fold_0
        chosen_utc = utc_0
        resolved_fold = 0

    formatted = format_utc_in_timezone(chosen_utc, cleaned_tz)
    return ResolvedSchedule(
        utc_datetime=chosen_utc,
        timezone_name=cleaned_tz,
        local_iso=chosen_local.isoformat(),
        local_label=formatted["local_label"],
        utc_offset_label=formatted["utc_offset_label"],
        dst_fold=resolved_fold,
    )


def parse_and_validate_local_schedule(
    *,
    local_date: str | None = None,
    local_time: str | None = None,
    scheduled_for: str | None = None,
    timezone_name: str,
    dst_fold: int | None = None,
    now_utc: datetime | None = None,
    min_lead_seconds: int = DEFAULT_MIN_LEAD_SECONDS,
    max_horizon_days: int = DEFAULT_MAX_HORIZON_DAYS,
    field_name: str = "scheduled_for",
) -> ResolvedSchedule:
    """Resolve EITHER (local_date + local_time) OR an ISO-8601 datetime string into UTC.

    Naive ISO strings (without an explicit offset or 'Z') are treated as wall-clock local times
    in `timezone_name` and go through strict DST gap/fold validation!
    """
    reference_now = (now_utc or datetime.now(tz=UTC)).astimezone(UTC)
    cleaned_tz, _zone = validate_iana_timezone(timezone_name)

    if local_date and local_time:
        resolved = parse_local_datetime_strict(
            local_date, local_time, cleaned_tz, dst_fold=dst_fold
        )
    elif scheduled_for and isinstance(scheduled_for, str):
        raw = scheduled_for.strip()
        if raw.endswith("Z") or raw.endswith("z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise ScheduleValidationError(
                "Invalid ISO-8601 scheduled datetime.",
                field_errors={field_name: ["Provide a valid ISO-8601 datetime or local_date + local_time."]},
            ) from exc

        if parsed.tzinfo is None:
            resolved = parse_local_datetime_strict(
                parsed.strftime("%Y-%m-%d"),
                parsed.strftime("%H:%M:%S"),
                cleaned_tz,
                dst_fold=dst_fold,
            )
        else:
            utc_dt = parsed.astimezone(UTC).replace(microsecond=0)
            formatted = format_utc_in_timezone(utc_dt, cleaned_tz)
            local_dt = utc_dt.astimezone(ZoneInfo(cleaned_tz))
            resolved = ResolvedSchedule(
                utc_datetime=utc_dt,
                timezone_name=cleaned_tz,
                local_iso=formatted["local_iso"],
                local_label=formatted["local_label"],
                utc_offset_label=formatted["utc_offset_label"],
                dst_fold=local_dt.fold,
            )
    else:
        raise ScheduleValidationError(
            "Provide a scheduled date and time (local_date + local_time, or scheduled_for ISO string).",
            field_errors={field_name: ["Scheduled date and time are required."]},
        )

    _check_future_bounds(
        resolved.utc_datetime,
        now_utc=reference_now,
        min_lead_seconds=min_lead_seconds,
        max_horizon_days=max_horizon_days,
        field_name=field_name,
    )
    return resolved


def classify_followup_bucket(
    remind_at_utc: datetime,
    status: str,
    tz_name: str = "UTC",
    *,
    now_utc: datetime | None = None,
) -> str:
    """Classify a follow-up reminder into UI/API sections:

    `completed` | `cancelled` | `snoozed` | `overdue` | `today` | `upcoming`.
    """
    if status == FollowUpStatus.COMPLETED.value:
        return "completed"
    if status == FollowUpStatus.CANCELLED.value:
        return "cancelled"

    reference_now = (now_utc or datetime.now(tz=UTC)).astimezone(UTC)
    aware_remind = (
        remind_at_utc.astimezone(UTC)
        if remind_at_utc.tzinfo is not None
        else remind_at_utc.replace(tzinfo=UTC)
    )

    if status == FollowUpStatus.SNOOZED.value and aware_remind > reference_now:
        return "snoozed"

    if aware_remind <= reference_now:
        return "overdue"

    try:
        _, zone = validate_iana_timezone(tz_name)
    except TimezoneValidationError:
        zone = UTC

    now_local_date = reference_now.astimezone(zone).date()
    remind_local_date = aware_remind.astimezone(zone).date()
    if remind_local_date == now_local_date:
        return "today"
    return "upcoming"
