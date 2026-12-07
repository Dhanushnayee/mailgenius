"""Domain choice constants for Phase 06 user profiles, preferences, roles, and audit events."""

from django.db import models


class UserRole(models.TextChoices):
    """Backend-controlled role foundation for future role-based access control."""

    INDIVIDUAL = "individual", "Individual user"
    STUDENT = "student", "Student"
    PROFESSIONAL = "professional", "Professional"
    JOB_SEEKER = "job_seeker", "Job seeker"
    RECRUITER = "recruiter", "Recruiter"
    BUSINESS = "business", "Business user"
    ADMIN = "admin", "Administrator"


class Industry(models.TextChoices):
    TECHNOLOGY = "technology", "Technology & Software"
    FINANCE = "finance", "Finance & Banking"
    HEALTHCARE = "healthcare", "Healthcare & Life Sciences"
    EDUCATION = "education", "Education & Research"
    CONSULTING = "consulting", "Consulting & Advisory"
    MARKETING = "marketing", "Marketing & Media"
    SALES_COMMERCE = "sales_commerce", "Sales & E-Commerce"
    HUMAN_RESOURCES = "human_resources", "Human Resources & Recruiting"
    LEGAL = "legal", "Legal & Compliance"
    MANUFACTURING = "manufacturing", "Manufacturing & Engineering"
    CUSTOMER_SERVICE = "customer_service", "Customer Support & Operations"
    NONPROFIT = "nonprofit", "Non-Profit & Government"
    CREATIVE = "creative", "Design & Creative Services"
    OTHER = "other", "Other"


class ExperienceLevel(models.TextChoices):
    STUDENT = "student", "Student / Intern"
    ENTRY = "entry", "Entry level (0–2 years)"
    MID = "mid", "Mid level (3–5 years)"
    SENIOR = "senior", "Senior (6–10 years)"
    LEAD = "lead", "Lead / Manager (10+ years)"
    EXECUTIVE = "executive", "Director / Executive"


class EmploymentStatus(models.TextChoices):
    STUDENT = "student", "Student"
    JOB_SEEKING = "job_seeking", "Actively job seeking"
    EMPLOYED_FULL_TIME = "employed_full_time", "Employed full-time"
    EMPLOYED_PART_TIME = "employed_part_time", "Employed part-time"
    FREELANCER = "freelancer", "Freelancer / Consultant"
    BUSINESS_OWNER = "business_owner", "Business owner / Founder"
    OTHER = "other", "Other"


class EducationLevel(models.TextChoices):
    HIGH_SCHOOL = "high_school", "High school / Secondary"
    ASSOCIATE = "associate", "Associate degree / Diploma"
    BACHELOR = "bachelor", "Bachelor's degree"
    MASTER = "master", "Master's degree"
    DOCTORATE = "doctorate", "Doctorate / PhD"
    BOOTCAMP = "bootcamp", "Professional certification / Bootcamp"
    PREFER_NOT_TO_SAY = "prefer_not_to_say", "Prefer not to say"


class EmailTone(models.TextChoices):
    PROFESSIONAL = "professional", "Professional"
    FORMAL = "formal", "Formal"
    FRIENDLY = "friendly", "Friendly"
    CASUAL = "casual", "Casual"
    PERSUASIVE = "persuasive", "Persuasive"
    POLITE = "polite", "Polite"
    CUSTOM = "custom", "Custom"


class EmailLength(models.TextChoices):
    SHORT = "short", "Short"
    MEDIUM = "medium", "Medium"
    DETAILED = "detailed", "Detailed"


class FormalityPreference(models.TextChoices):
    VERY_FORMAL = "very_formal", "Very formal"
    FORMAL = "formal", "Formal"
    BALANCED = "balanced", "Balanced"
    RELAXED = "relaxed", "Relaxed"


class WritingStyle(models.TextChoices):
    CLEAR_DIRECT = "clear_direct", "Clear & direct"
    WARM_EMPATHETIC = "warm_empathetic", "Warm & empathetic"
    EXECUTIVE_CONCISE = "executive_concise", "Executive & concise"
    DETAILED_STRUCTURED = "detailed_structured", "Detailed & structured"
    PERSUASIVE_ACTION = "persuasive_action", "Persuasive & action-oriented"


class SignatureBehavior(models.TextChoices):
    INCLUDE_DEFAULT = "include_default", "Include default signature automatically"
    INCLUDE_NEW_ONLY = "include_new_only", "Include on new emails only"
    MANUAL = "manual", "Ask before adding signature"
    NONE = "none", "Do not include signature"


class ThemePreference(models.TextChoices):
    LIGHT = "light", "Light"
    DARK = "dark", "Dark"
    SYSTEM = "system", "System"


class DateFormatPreference(models.TextChoices):
    ISO = "YYYY-MM-DD", "YYYY-MM-DD (2026-12-04)"
    US = "MM/DD/YYYY", "MM/DD/YYYY (12/04/2026)"
    EU = "DD/MM/YYYY", "DD/MM/YYYY (04/12/2026)"
    READABLE = "MMM D, YYYY", "MMM D, YYYY (Dec 4, 2026)"


class TimeFormatPreference(models.TextChoices):
    H12 = "12h", "12-hour (2:30 PM)"
    H24 = "24h", "24-hour (14:30)"


class SupportedLanguage(models.TextChoices):
    EN = "en", "English"
    ES = "es", "Spanish"
    FR = "fr", "French"
    DE = "de", "German"
    PT = "pt", "Portuguese"
    IT = "it", "Italian"
    HI = "hi", "Hindi"
    TE = "te", "Telugu"
    TA = "ta", "Tamil"
    ZH = "zh", "Chinese (Simplified)"
    JA = "ja", "Japanese"
    KO = "ko", "Korean"
    AR = "ar", "Arabic"


class UseCase(models.TextChoices):
    JOB_APPLICATIONS = "job_applications", "Job applications"
    ACADEMIC_EMAILS = "academic_emails", "Academic emails"
    BUSINESS_COMMUNICATION = "business_communication", "Business communication"
    CLIENT_COMMUNICATION = "client_communication", "Client communication"
    HR_COMMUNICATION = "hr_communication", "HR communication"
    CUSTOMER_SUPPORT = "customer_support", "Customer support"
    PERSONAL_EMAILS = "personal_emails", "Personal emails"
    MEETING_REQUESTS = "meeting_requests", "Meeting requests"
    FOLLOW_UP_EMAILS = "follow_up_emails", "Follow-up emails"
    OTHER = "other", "Other"


class AuditAction(models.TextChoices):
    PROFILE_UPDATED = "profile_updated", "Profile updated"
    AVATAR_UPLOADED = "avatar_uploaded", "Avatar uploaded"
    AVATAR_REMOVED = "avatar_removed", "Avatar removed"
    ONBOARDING_UPDATED = "onboarding_updated", "Onboarding progress saved"
    ONBOARDING_COMPLETED = "onboarding_completed", "Onboarding completed"
    ONBOARDING_RESTARTED = "onboarding_restarted", "Onboarding restarted"
    PREFERENCES_UPDATED = "preferences_updated", "Preferences updated"
    PASSWORD_CHANGED = "password_changed", "Password changed"
    EMAIL_CHANGE_REQUESTED = "email_change_requested", "Email change requested"
    EMAIL_CHANGE_CONFIRMED = "email_change_confirmed", "Email change confirmed"
    DATA_EXPORTED = "data_exported", "Personal data exported"
    ACCOUNT_DELETION_REQUESTED = "account_deletion_requested", "Account deletion requested"
    ACCOUNT_DELETION_CONFIRMED = "account_deletion_confirmed", "Account deletion confirmed"
    GOOGLE_ACCOUNT_CONNECTED = "google_account_connected", "Google account connected"
    GOOGLE_ACCOUNT_REAUTHORIZED = "google_account_reauthorized", "Google account reauthorized"
    GOOGLE_ACCOUNT_VERIFIED = "google_account_verified", "Google account connection verified"
    GOOGLE_ACCOUNT_DISCONNECTED = "google_account_disconnected", "Google account disconnected"
    GOOGLE_OAUTH_FAILED = "google_oauth_failed", "Google OAuth attempt failed"
    GMAIL_SCOPE_AUTHORIZED = "gmail_scope_authorized", "Gmail read-only scope authorized"
    GMAIL_SYNC_STARTED = "gmail_sync_started", "Gmail sync started"
    GMAIL_SYNC_COMPLETED = "gmail_sync_completed", "Gmail sync completed"
    GMAIL_SYNC_FAILED = "gmail_sync_failed", "Gmail sync failed"
    GMAIL_SYNC_PAUSED = "gmail_sync_paused", "Gmail sync paused"
    GMAIL_SYNC_RESUMED = "gmail_sync_resumed", "Gmail sync resumed"
    GMAIL_SEND_SCOPE_AUTHORIZED = "gmail_send_scope_authorized", "Gmail send scope authorized"
    GMAIL_SEND_REQUESTED = "gmail_send_requested", "Gmail send requested"
    GMAIL_SEND_ACCEPTED = "gmail_send_accepted", "Gmail send accepted by provider"
    GMAIL_SEND_FAILED = "gmail_send_failed", "Gmail send failed"
    GMAIL_SEND_UNCERTAIN = "gmail_send_uncertain", "Gmail send outcome uncertain"
    GMAIL_SEND_RECONCILED = "gmail_send_reconciled", "Gmail send status reconciled"
    GMAIL_ATTACHMENT_UPLOADED = "gmail_attachment_uploaded", "Gmail outgoing attachment uploaded"
    GMAIL_ATTACHMENT_DELETED = "gmail_attachment_deleted", "Gmail outgoing attachment deleted"
    RESUME_UPLOADED = "resume_uploaded", "Resume uploaded"
    RESUME_PARSED = "resume_parsed", "Resume structured profile parsed"
    RESUME_UPDATED = "resume_updated", "Resume updated"
    RESUME_ANALYZED = "resume_analyzed", "Resume quality and ATS estimate analyzed"
    RESUME_MATCHED_JOB = "resume_matched_job", "Resume matched against job description"
    RESUME_IMPROVED = "resume_improved", "Resume improvement suggestions generated"
    RESUME_DELETED = "resume_deleted", "Resume deleted"
    DOCUMENT_UPLOADED = "document_uploaded", "AI document uploaded"
    DOCUMENT_UPDATED = "document_updated", "AI document metadata updated"
    DOCUMENT_SUMMARIZED = "document_summarized", "AI document summarized"
    DOCUMENT_QUESTION_ASKED = "document_question_asked", "AI document question asked"
    DOCUMENT_EXTRACTED = "document_extracted", "AI document structured data extracted"
    DOCUMENT_COMPARED = "document_compared", "AI documents compared"
    DOCUMENT_DELETED = "document_deleted", "AI document deleted"
    VOICE_TRANSCRIBED = "voice_transcribed", "Voice audio transcribed"
    VOICE_EMAIL_GENERATED = "voice_email_generated", "Email generated from voice transcript"
    SCHEDULED_EMAIL_CREATED = "scheduled_email_created", "Scheduled email created"
    SCHEDULED_EMAIL_UPDATED = "scheduled_email_updated", "Scheduled email updated"
    SCHEDULED_EMAIL_RESCHEDULED = "scheduled_email_rescheduled", "Scheduled email rescheduled"
    SCHEDULED_EMAIL_CANCELLED = "scheduled_email_cancelled", "Scheduled email cancelled"
    SCHEDULED_EMAIL_SENT = "scheduled_email_sent", "Scheduled email accepted by Gmail"
    SCHEDULED_EMAIL_FAILED = "scheduled_email_failed", "Scheduled email send failed"
    SCHEDULED_EMAIL_UNCERTAIN = "scheduled_email_uncertain", "Scheduled email outcome uncertain"
    SCHEDULED_EMAIL_REAUTH_REQUIRED = (
        "scheduled_email_reauth_required",
        "Scheduled email requires Gmail reauthorization",
    )
    FOLLOWUP_CREATED = "followup_created", "Follow-up reminder created"
    FOLLOWUP_UPDATED = "followup_updated", "Follow-up reminder updated"
    FOLLOWUP_COMPLETED = "followup_completed", "Follow-up reminder completed"
    FOLLOWUP_SNOOZED = "followup_snoozed", "Follow-up reminder snoozed"
    FOLLOWUP_CANCELLED = "followup_cancelled", "Follow-up reminder cancelled"
    FOLLOWUP_DRAFT_GENERATED = "followup_draft_generated", "AI follow-up draft suggestion generated"
    AUTOMATION_CREATED = "automation_created", "Email automation rule created"
    AUTOMATION_UPDATED = "automation_updated", "Email automation rule updated"
    AUTOMATION_APPROVED = "automation_approved", "Email automation sending explicitly approved"
    AUTOMATION_APPROVAL_REVOKED = (
        "automation_approval_revoked",
        "Email automation send approval invalidated after edit",
    )
    AUTOMATION_PAUSED = "automation_paused", "Email automation rule paused"
    AUTOMATION_RESUMED = "automation_resumed", "Email automation rule resumed"
    AUTOMATION_DELETED = "automation_deleted", "Email automation rule deleted"
    AUTOMATION_EXECUTED = "automation_executed", "Email automation rule executed"
    AUTOMATION_FAILED = "automation_failed", "Email automation rule execution failed"
    ADMIN_USER_SUSPENDED = "admin_user_suspended", "Administrator suspended user account"
    ADMIN_USER_REACTIVATED = "admin_user_reactivated", "Administrator reactivated user account"
    ADMIN_USER_ROLE_CHANGED = "admin_user_role_changed", "Administrator updated user role"
    ADMIN_PLAN_CREATED = "admin_plan_created", "Administrator created subscription plan"
    ADMIN_PLAN_UPDATED = "admin_plan_updated", "Administrator updated subscription plan"
    SUBSCRIPTION_CHECKOUT_INITIATED = (
        "subscription_checkout_initiated",
        "Subscription checkout session initiated",
    )
    SUBSCRIPTION_ACTIVATED = "subscription_activated", "Subscription activated"
    SUBSCRIPTION_PLAN_CHANGED = "subscription_plan_changed", "Subscription plan changed"
    SUBSCRIPTION_CANCELLED = "subscription_cancelled", "Subscription cancelled"
    SUBSCRIPTION_RESUMED = "subscription_resumed", "Subscription resumed"
    PAYMENT_VERIFIED = "payment_verified", "Payment cryptographically verified"
    PAYMENT_FAILED = "payment_failed", "Payment failed"
    INVOICE_GENERATED = "invoice_generated", "Verified invoice generated"
    ANALYTICS_EXPORTED = "analytics_exported", "Personal analytics CSV exported"
    NOTIFICATION_PREFERENCES_UPDATED = (
        "notification_preferences_updated",
        "Notification preferences updated",
    )


ALLOWED_USE_CASE_VALUES = frozenset(UseCase.values)
ONBOARDING_MIN_STEP = 1
ONBOARDING_MAX_STEP = 6
ACCOUNT_DELETION_CONFIRMATION_PHRASE = "DELETE MY ACCOUNT"
