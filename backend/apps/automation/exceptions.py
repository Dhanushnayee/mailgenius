"""Typed domain exceptions for Phase 18 scheduling, follow-ups, and automation."""


class AutomationError(Exception):
    """Base error with safe user-facing message, machine code, and HTTP status hint."""

    status_code = 400
    default_code = "automation_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        field_errors: dict | None = None,
        extra: dict | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        if status_code is not None:
            self.status_code = status_code
        self.field_errors = field_errors or {}
        self.extra = extra or {}


class ScheduleValidationError(AutomationError):
    status_code = 400
    default_code = "schedule_validation_error"


class TimezoneValidationError(ScheduleValidationError):
    default_code = "invalid_timezone"


class DSTNonexistentTimeError(ScheduleValidationError):
    """Raised when a local wall-clock time falls inside a spring-forward DST gap."""

    default_code = "dst_nonexistent_time"


class DSTAmbiguousTimeError(ScheduleValidationError):
    """Raised when a local wall-clock time occurs twice during a fall-back DST transition."""

    default_code = "dst_ambiguous_time"


class ScheduleConflictError(AutomationError):
    status_code = 409
    default_code = "schedule_conflict"


class ScheduleStateError(AutomationError):
    status_code = 409
    default_code = "invalid_schedule_state"


class RuleValidationError(AutomationError):
    status_code = 400
    default_code = "invalid_automation_rule"


class ApprovalRequiredError(AutomationError):
    status_code = 409
    default_code = "send_approval_required"


class QuotaExceededError(AutomationError):
    status_code = 429
    default_code = "automation_quota_exceeded"


class ResourceNotFoundError(AutomationError):
    status_code = 404
    default_code = "not_found"


class LoopPreventionError(AutomationError):
    status_code = 409
    default_code = "automation_loop_prevented"


class SchedulerDisabledError(AutomationError):
    status_code = 503
    default_code = "scheduler_disabled"
