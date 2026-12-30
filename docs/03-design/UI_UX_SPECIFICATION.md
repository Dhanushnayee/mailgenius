# MailGenius AI — Global UI/UX Design Specification

**Status:** `[DOCUMENTED]` (Phase 01 Specification — Visual components are **not** implemented yet)  
**Design Target:** Clean, calm, high-trust professional SaaS workspace (light & dark themes, WCAG 2.2 AA)  
**Cross-References:** [`DESIGN_SYSTEM.md`](./DESIGN_SYSTEM.md) | [`../01-product/PAGE_INVENTORY.md`](../01-product/PAGE_INVENTORY.md)

---

## 1. Visual Design Direction

MailGenius AI handles serious daily communication (job applications, executive outreach, academic correspondence, customer replies). The interface must feel **focused, crisp, fast, and trustworthy**—never noisy, gimmicky, or cluttered.

- **Clean & Minimal:** Clear surface hierarchy (canvas → subtle panel → elevated popover), crisp `1px` borders over heavy drop shadows, generous but purposeful whitespace.
- **Professional Visual Hierarchy:** Every screen has exactly one primary page heading (`h1`), one clear primary CTA, and calm secondary/tertiary actions.
- **Readable Communication First:** Emails, diffs, summaries, and rich-text editors stay comfortable to read (`65–78ch` optimal line measure for prose; full available width reserved for split compare views and data tables).
- **Zero Fake Status Clutter:** No animated decorative telemetry, fake live feeds, or unnecessary badge sprawl.

---

## 2. Global Application Shell Architecture (`AppShell`)

All authenticated workspace screens (`/app/*`) and admin screens (`/admin/*`) use a strict, deterministic viewport-locked shell:

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ GLOBAL NAVBAR (fixed height: 56px, full width, z-30, border-b)          │
│ [≡ Collapse] [Logo]       [⌘K Quick Search]     [Theme] [Alerts] [User] │
├──────────────────┬──────────────────────────────────────────────────────┤
│ SIDEBAR          │ MAIN WORKSPACE (flex-1, min-w-0)                     │
│ (w: 248px open,  │ (overflow-y: auto; independent vertical scroll)       │
│  w: 68px icon)   │                                                      │
│                  │  ┌────────────────────────────────────────────────┐  │
│ [ + New Email ]  │  │ Reusable PageContainer (px-4 sm:px-6 lg:px-8)  │  │
│                  │  │                                                │  │
│ (overflow-y:auto │  │  PageHeader (title, subtitle, primary actions) │  │
│  independent     │  │  ────────────────────────────────────────────  │  │
│  scroll region)  │  │  Page Body (responsive grid / split workspace) │  │
│                  │  │                                                │  │
│ Footer: Quota    │  └────────────────────────────────────────────────┘  │
└──────────────────┴──────────────────────────────────────────────────────┘
```

### 2.1 Mandatory Shell Rules (10 Rules)
1. **Single Global Navbar:** Exactly one persistent top bar (`56px` / `3.5rem`) per authenticated screen. Never stack two full-width global navbars.
2. **Fixed / Independently Scrollable Sidebar:** Outer shell uses `h-dvh overflow-hidden flex flex-col`. Inner row uses `flex-1 min-h-0 flex overflow-hidden`. Sidebar applies `overflow-y-auto overscroll-contain`.
3. **Independently Scrollable Main Workspace:** Main `<main>` applies `flex-1 min-w-0 overflow-y-auto overscroll-contain`.
4. **Sidebar Scroll Isolation:** Scrolling a tall sidebar menu **must never** move the main content pane.
5. **Main Content Scroll Isolation:** Scrolling a long email, table, or settings page **must never** shift or hide the sidebar or global navbar.
6. **Consistent Navigation Behavior:** Active route highlighted with subtle tinted surface + crisp left accent indicator + `aria-current="page"`. Scroll position resets to top on route changes (preserved on `Back` where expected).
7. **Collapsible Sidebar:** Desktop toggle collapses sidebar from `248px` (icon + label + group headers) to `68px` (icon + keyboard/hover tooltip). State persists in `localStorage` (`mg_sidebar_collapsed`).
8. **Responsive Mobile Navigation:** Below `1024px` (`lg`), sidebar hides off-canvas and opens as an accessible slide-over drawer (`280px` wide) with backdrop scrim, focus trap, and `Esc`/route-change auto-close.
9. **Reusable Page Containers:** Standard `PageContainer` component with predictable max-widths (`prose`: `768px`, `settings`: `1024px`, `default`: `1280px`, `wide`: `1440px`, `full`: `100%` for split composer/inbox).
10. **Consistent Page Headers:** Standard `PageHeader` with optional breadcrumb, `<h1>` title, concise 1-line subtitle, and right-aligned action cluster that wraps cleanly on narrow screens.

### 2.2 Sidebar Navigation Information Architecture

**Workspace Sidebar (`/app/*`):**
- **Primary CTA:** `+ New Email` → `/app/compose`
- **Core:** `Dashboard` (`/app/dashboard`)
- **AI Studio:**
  - `Email Generator` (`/app/generate`)
  - `Email Editor` (`/app/editor`)
  - `Smart Reply` (`/app/smart-reply`)
  - `Translator` (`/app/translator`)
  - `Summarizer` (`/app/summarizer`)
  - `Subject Lines` (`/app/subject-generator`)
  - `Career Assistant` (`/app/career`)
  - `Voice to Email` (`/app/voice`)
- **Library & Files:**
  - `Templates` (`/app/templates`)
  - `My Templates` (`/app/my-templates`)
  - `Email History` (`/app/history`)
  - `Documents` (`/app/documents`)
- **Gmail:**
  - `Inbox` (`/app/gmail/inbox`)
  - `Conversations` (`/app/gmail/conversations`)
  - `Drafts` (`/app/gmail/drafts`)
  - `Sent` (`/app/gmail/sent`)
  - `Accounts` (`/app/gmail/accounts`)
  - `Gmail Settings` (`/app/gmail/settings`)
- **Automation:**
  - `Scheduled` (`/app/automation/scheduled`)
  - `Reminders` (`/app/automation/reminders`)
  - `Workflows` (`/app/automation/workflows`)
  - `History` (`/app/automation/history`)
- **Footer Block (Pinned at Sidebar Bottom):** Compact monthly AI quota meter bar + `Settings` (`/app/account/profile`) + `Admin Console` link (rendered **only** for `support_admin` / `super_admin`).

**Admin Sidebar (`/admin/*`):**
- `Back to Workspace` (optional) + `Overview` (`/admin`), `Users` (`/admin/users`), `Roles & Permissions` (`/admin/roles`), `Subscriptions` (`/admin/subscriptions`), `AI Usage` (`/admin/ai-usage`), `System Health` (`/admin/system`), `Audit Logs` (`/admin/audit-logs`).

---

## 3. Core Layout Efficiency & Discipline Rules

- **No Unnecessary Blank Spaces:** Fill split AI workspaces (`5/7` or `6/6` grid) cleanly; avoid giant half-empty vertical gaps between cards.
- **No Oversized Empty Cards:** Empty states sit comfortably centered at natural height (`py-12 px-6`), never stretched across an awkward `900px` blank box.
- **Avoid Repeated Nested Containers:** Never wrap a card inside a card inside a bordered panel unless showing an actual nested preview (like an email signature preview). Max 1 level of card nesting.
- **Align Related Components:** Maintain a consistent `4px` / `8px` spacing rhythm and uniform baseline alignment across sibling KPI cards, form rows, and toolbar controls.
- **Prevent Text Overflow:** Apply `min-w-0` on flex/grid children, `truncate` (with full tooltip) on single-line subjects/emails, and `break-words` on user-generated bodies/URLs.
- **Prevent Component Overlap:** Sticky toolbars/footers reserve explicit spacing; dropdowns and modals render in portals with disciplined z-index layers (`base: 0`, `sticky: 10`, `navbar: 30`, `drawer: 40`, `modal: 50`, `toast: 60`).
- **No Unintended Horizontal Scrolling:** Root viewport never scrolls horizontally. Wide data tables or sanitized HTML email tables sit inside local `overflow-x-auto` containers.
- **Consistent Component Heights:** Primary form controls and buttons align on identical heights (`sm: 32px`, `md: 40px`, `lg: 44px`).
- **Long Email Readability:** Composer and Gmail reader cap single-column prose width (or keep comfortable inner padding `24px–32px`) with `line-height: 1.65` and sticky formatting toolbar so controls remain reachable while scrolling.

---

## 4. Reusable Page Layout Patterns

| Pattern | Used On | Structure |
|---|---|---|
| **A. Split Studio (5/7 or 6/6)** | Generator, Editor, Smart Reply, Translator, Summarizer, Subjects, Career, Voice | Left: structured inputs / source text. Right: generated variant tabs, diff view, or structured cards with sticky copy/save/open actions. Stacks cleanly below `1024px`. |
| **B. Full-Height Composer** | Email Workspace (`/app/compose`) | Compact recipient header + full flexible TipTap canvas + sticky formatting bar + attachment strip + bottom action bar + optional collapsible right AI assistant drawer. |
| **C. KPI + Table Overview** | Dashboard, Usage Stats, Admin Dashboard, AI Usage | Row of 4 uniform KPI cards (`tabular-nums`) → responsive 2-col charts or 8/4 primary table + side widgets. |
| **D. Filterable Card Grid** | Templates, My Templates, Connected Accounts, Workflows | Top search + filter strip → uniform-height 1/2/3-col card grid → pagination bar. |
| **E. Filterable Data Table** | Email History, Documents, Scheduled, Automation History, Admin Users, Audit Logs | Search + filter controls → clean bordered table with subtle row hover → pagination bar. Converts to stacked mobile cards `<768px`. |
| **F. Master-Detail Mail View** | Gmail Conversations, Email Versions | Left scrollable list (`340px–380px`) + right independent reading/diff pane on `xl+`; sequential list → detail route on smaller viewports. |
| **G. Settings Sub-Nav** | Account (`/app/account/*`) | Left narrow sub-nav (`210px`) + right `max-w-3xl` form column on desktop; horizontal scrolling tab bar on mobile. |

---

## 5. Responsive Behavior Matrix

| Viewport Tier | Width Range | Sidebar | Grids | Data Tables | Editor Toolbar |
|---|---|---|---|---|---|
| **Mobile** | `360px – 767px` | Off-canvas drawer | 1 column | Stacked summary cards | Horizontal scroll or grouped overflow menu |
| **Tablet** | `768px – 1023px` | Off-canvas drawer | 2 columns | Compact table (hide low-priority cols) | Single/2-row wrap |
| **Laptop** | `1024px – 1279px` | Collapsible (defaults open or collapsed on split views) | 2–3 columns / 5-7 split | Full table | Full visible toolbar |
| **Desktop** | `1280px – 1920px+` | Fixed `248px` (user-collapsible) | 3–4 columns / Master-detail | Full table with generous spacing | Full toolbar + optional AI side drawer |

---

## 6. Accessibility Standards (Target: WCAG 2.2 Level AA)

- **Landmarks:** Every page provides `<header>`, `<nav aria-label="...">`, `<main id="main-content">`, and `<footer>` (where applicable) plus a visible-on-focus **Skip to main content** link.
- **Keyboard Operability:** 100% of interactive controls (dropdowns, modals, tabs, switches, recipient chips, TipTap toolbar, copy buttons) operable via keyboard alone (`Tab`, `Shift+Tab`, `Enter`, `Space`, `Esc`, arrow keys for radio groups/tabs/menus).
- **Focus Management:**
  - High-contrast visible `:focus-visible` ring on every focusable element (never `outline: none` without replacement).
  - Modals/drawers trap focus while open and restore focus to the triggering button upon close.
  - Route navigation moves programmatic focus or announces the new page title (`document.title = "<Page> — MailGenius AI"`).
- **Color & Contrast:** Normal text >= `4.5:1`, large text/UI boundaries >= `3.0:1` in **both** light and dark themes. Never convey status, errors, recording state, or diffs by color alone—always pair with icon + text label (`<ins>`/`<del>` for diffs).
- **Motion Sensitivity:** Honor `@media (prefers-reduced-motion: reduce)` by disabling non-essential transitions and shimmering animations.
- **Forms & Live Regions:** Explicit `<label>` associations, `aria-invalid` + `aria-describedby` inline error links, polite `aria-live="polite"` for autosave/toasts/filter counts, `role="alert"` for critical failures.
- **Multilingual Script Rendering:** Apply proper `lang` attributes (`lang="en"`, `lang="te"`, `lang="hi"`, etc.) and `dir="rtl"` for RTL translated emails (e.g., Arabic) using fonts with full Indic/Unicode glyph coverage.

---

## 7. Interaction Safety Guardrails

1. **Mandatory Send Confirmation:** Clicking **Send** opens a structured confirmation modal summarizing `From`, recipient count (`To`/`CC`/`BCC`), `Subject` (warns if empty), attachment names (warns if body mentions `"attached"` with zero attachments), and irreversible warning.
2. **Destructive Actions:** Deleting custom templates, documents, drafts, disconnecting Gmail, or deleting an account require explicit confirmation with focus defaulting to **Cancel**.
3. **Unsaved Changes Protection:** Navigating away from a dirty composer/settings form triggers a clean custom confirmation modal (never `window.alert`/`window.confirm` browser blocks).
4. **Input Preservation on Error:** Failed AI requests or validation errors **never** clear what the user typed.
