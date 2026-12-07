# MailGenius AI — User Preferences Reference

**Status:** `[IMPLEMENTED — PHASE 06]`  
**Model:** `accounts.UserPreferences` (`accounts_user_preferences`)  
**Endpoints:** `GET /api/v1/preferences/`, `PATCH /api/v1/preferences/`

---

## 1. AI Writing Preferences (`/app/settings/writing`)

These defaults are stored in PostgreSQL now so upcoming AI writing modules (Phases 08–11) can read verified per-user preferences without hardcoding assumptions. *(No Gemini API calls are triggered in Phase 6.)*

| Field | Default | Allowed Values / Constraints |
|---|---|---|
| `default_email_tone` | `professional` | `professional`, `formal`, `friendly`, `casual`, `persuasive`, `polite`, `custom` |
| `custom_tone_description` | `""` | Max 200 chars, no CRLF; required when `default_email_tone = "custom"` and submitted |
| `default_email_length` | `medium` | `short`, `medium`, `detailed` |
| `preferred_writing_language` | `en` | `en`, `es`, `fr`, `de`, `pt`, `it`, `hi`, `te`, `ta`, `zh`, `ja`, `ko`, `ar` |
| `formality_preference` | `balanced` | `very_formal`, `formal`, `balanced`, `relaxed` |
| `writing_style` | `clear_direct` | `clear_direct`, `warm_empathetic`, `executive_concise`, `detailed_structured`, `persuasive_action` |
| `signature_behavior` | `include_default` | `include_default`, `include_new_only`, `manual`, `none` |
| `default_signature_text` | `""` | Max 500 chars plain text |

---

## 2. Application Preferences (`/app/settings/application`)

| Field | Default | Allowed Values / Sync Behavior |
|---|---|---|
| `theme` | `system` | `light`, `dark`, `system` — synced bidirectionally with `ThemeContext` and cached as non-sensitive UI preference in `localStorage` (`mg_theme`) for anti-flash rendering; Navbar theme toggle/menu also persists to `PATCH /api/v1/preferences/` |
| `interface_language` | `en` | Same allowlist as `SupportedLanguage` |
| `timezone` | `UTC` | Validated against Python `zoneinfo.available_timezones()`; synced atomically with `UserProfile.timezone` |
| `date_format` | `YYYY-MM-DD` | `YYYY-MM-DD`, `MM/DD/YYYY`, `DD/MM/YYYY`, `MMM D, YYYY` |
| `time_format` | `12h` | `12h`, `24h` |

*(Desktop compact sidebar toggle `mg_sidebar_collapsed` remains a local non-sensitive browser display setting.)*

---

## 3. Notification Preferences (`/app/settings/notifications`)

> **Honest Delivery Scope:** In Phase 6, these toggles persist user consent and notification preferences in PostgreSQL and record audit events when modified. Automated email/push notification delivery jobs (scheduled email reminders, follow-up alerts, quota alerts) are implemented in later phases (Phases 18–19). Security notices for verified email-change requests already reuse the Phase 5 email abstraction.

| Field | Default | Purpose |
|---|---|---|
| `email_notifications` | `true` | Master toggle for non-critical product emails |
| `product_updates` | `false` | Release notes and feature announcements (opt-in) |
| `security_notifications` | `true` | Sign-in, password change, and account security alerts |
| `usage_alerts` | `true` | Monthly AI quota notifications (Phase 19) |
| `scheduled_email_reminders` | `true` | Dispatch reminders for scheduled emails (Phase 18) |
| `follow_up_reminders` | `true` | Reply follow-up notifications (Phase 18) |
