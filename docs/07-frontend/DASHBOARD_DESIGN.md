# MailGenius AI — Dashboard Design Specification

**Status:** `[UPDATED — PHASE 07]`  
**Primary Route:** `/app/dashboard`  
**Components:** `src/pages/app/DashboardPage.jsx` + `src/components/dashboard/*`

---

## 1. Data Honesty & Zero-Fabrication Contract

Every metric, checklist step, and activity item on `/app/dashboard` originates from authenticated PostgreSQL API calls (`GET /api/v1/dashboard/{overview,activity,productivity,getting-started}/`):

- No fabricated email counts, fake open rates, simulated AI generations, or synthetic recent-activity entries are rendered.
- Metrics belonging to future phases (Phases 08, 09, 14, 16, 18) explicitly render `—` or `0` with clear phase availability labels and direct navigation links to the prepared module page.
- Real persisted metrics (profile completion percentage, notification channels configured, 7-day `AccountAuditLog` counts, onboarding progress) display live database values in `tabular-nums`.

---

## 2. Dashboard Sections

1. **Welcome Section (`WelcomeSection.jsx`):**
   - Time-of-day personalized greeting using the authenticated user's real first name/full name.
   - Contextual metadata strip: formatted local date, role label, and live profile completion percentage.
   - Primary actions: **Compose Email** (`/app/email/compose`) and **My Profile** (`/app/profile`).
2. **Overview Statistics (`OverviewCards.jsx`):**
   - Six clean single-elevation cards: *Total Emails Created*, *Emails Sent*, *Draft Emails*, *AI Generations*, *Scheduled Emails*, and *Connected Gmail Accounts*.
   - Responsive grid: `1` column (mobile) → `2` columns (`sm`) → `3` columns (`xl`).
3. **Quick Actions (`QuickActions.jsx`):**
   - Seven direct workspace launch cards: *Compose Email*, *Generate AI Email*, *Rewrite Email*, *Grammar Checker*, *Smart Reply*, *Create Template*, and *Connect Gmail*.
4. **Recent Activity (`RecentActivity.jsx`):**
   - Backed by `GET /api/v1/dashboard/activity/?category=<cat>&limit=8`.
   - Accessible category tabs (`All`, `Account`, `Emails`, `Drafts`, `AI`, `Templates`, `Gmail`, `Sent`) displaying real `AccountAuditLog` records and honest empty states for upcoming modules.
5. **Getting Started Checklist (`GettingStartedCard.jsx`):**
   - Progress bar and checklist driven by `GET /api/v1/dashboard/getting-started/`, tracking real Phase 06 setup completion alongside future-phase milestones.
6. **Productivity Overview (`ProductivityOverview.jsx`):**
   - Displays verified 7-day account activity, active AI writing defaults (tone, length, language, writing style), profile readiness progress, and honest Phase 08/09/19 integration notes.

---

## 3. Loading & Error Resilience

- Initial load displays proportional `Skeleton` placeholders without layout shift.
- API failures render an accessible `ErrorState` with a one-click **Try again** reload trigger rather than silent blank panels.
