# MailGenius AI — Design System Specification

**Status:** `[IMPLEMENTED — PHASE 04]` *(Core tokens, Light/Dark themes, and 24 reusable UI component modules implemented in `src/styles/` and `src/components/ui/`; advanced feature-specific primitives such as TipTap rich text, recipient chips, 6-digit OTP, and Recharts series remain `[PLANNED]` for Phases 05–19)*  
**Styling Engine:** Tailwind CSS v4 (`@import 'tailwindcss';` + `@custom-variant dark (&:where(.dark, .dark *));` + modular CSS custom properties in `src/styles/{tokens,themes,globals,utilities}.css`)  
**Theme Support:** Full **Light**, **Dark**, and **System** OS preference sync (`mg_theme` key, pre-paint anti-flash script in `index.html`)  
**Implemented Font Pairing:** `Plus Jakarta Sans` (display/headings) + `Public Sans` (body UI) + `JetBrains Mono` (code & tabular numerals) — upgraded from generic `Inter` for clearer typographic distinction  
**Contrast Refinement:** Muted light text darkened from `#64748B` to `#596678` (`>= 5.2:1` on `#FFFFFF`), and dark-mode solid primary buttons keep `#2563EB` fill with `#FFFFFF` text (`5.17:1` AA)  
**Cross-References:** [`UI_IMPLEMENTATION.md`](./UI_IMPLEMENTATION.md) | [`UI_UX_SPECIFICATION.md`](./UI_UX_SPECIFICATION.md) | [`../PHASE_4_FRONTEND.md`](../PHASE_4_FRONTEND.md)

---

## 1. Color System & Semantic Tokens

Semantic tokens decouple components from raw palette colors, guaranteeing WCAG 2.2 AA contrast in both Light and Dark themes.

### 1.1 Brand & Accent Direction
- **Primary Brand Accent:** Deep Indigo-Blue (`#2563EB` light / `#3B82F6` dark) — signals reliability, communication clarity, and modern SaaS craft.
- **Neutral Base:** Crisp Slate neutrals (cool-balanced, low glare in light mode; rich `#0B1120` / `#0F172A` surfaces in dark mode—avoiding harsh pure `#000000`).
- **Restraint Rule:** Reserve saturated primary accent for primary CTAs, active nav indicators, focus rings, and links. Avoid heavy rainbow gradients across dashboard chrome.

### 1.2 Semantic Token Table

| Token (`CSS Variable`) | Light Theme Value | Dark Theme Value | Usage |
|---|---|---|---|
| `--bg-canvas` | `#F8FAFC` (Slate 50) | `#0B1120` (Deep Slate) | App workspace background behind cards |
| `--bg-surface` | `#FFFFFF` | `#111827` (Gray/Slate 900) | Primary cards, editor paper, navbar, sidebar |
| `--bg-surface-subtle` | `#F1F5F9` (Slate 100) | `#1E293B` (Slate 800) | Secondary panels, table headers, hover rows, input disabled |
| `--bg-surface-elevated` | `#FFFFFF` | `#1F2937` | Dropdowns, popovers, modals, toasts |
| `--border-default` | `#E2E8F0` (Slate 200) | `#1F2937` / `#293548` | Card dividers, navbar/sidebar hairlines, table rules |
| `--border-strong` | `#CBD5E1` (Slate 300) | `#334155` (Slate 700) | Input borders, segmented controls |
| `--text-primary` | `#0F172A` (Slate 900) | `#F8FAFC` (Slate 50) | Headings, primary body copy, active values |
| `--text-secondary` | `#475569` (Slate 600) | `#CBD5E1` (Slate 300) | Subtitles, metadata, secondary labels (`>=4.5:1`) |
| `--text-muted` | `#64748B` (Slate 500) | `#94A3B8` (Slate 400) | Helper text, timestamps, placeholders (verify contrast!) |
| `--brand-primary` | `#2563EB` (Blue 600) | `#3B82F6` (Blue 500) | Primary CTA fill, active accents |
| `--brand-primary-hover` | `#1D4ED8` (Blue 700) | `#60A5FA` (Blue 400) | Primary CTA hover |
| `--brand-primary-fg` | `#FFFFFF` | `#0B1120` / `#FFFFFF` | Text on primary button (check `>=4.5:1`: `#2563EB` + `#FFFFFF` = `5.17:1`) |
| `--brand-soft-bg` | `#EFF6FF` (Blue 50) | `rgba(59,130,246,0.16)` | Active sidebar item fill, selected radio card tint |
| `--brand-soft-text` | `#1D4ED8` (Blue 700) | `#93C5FD` (Blue 300) | Active sidebar text/icon |
| `--status-success-bg` | `#ECFDF5` | `rgba(16,185,129,0.15)` | Sent, Verified, Ready, Healthy badges |
| `--status-success-text` | `#047857` | `#6EE7B7` | Success foreground |
| `--status-warning-bg` | `#FFFBEB` | `rgba(245,158,11,0.15)` | Scheduled, Quota Near Limit, Reconnect Warning |
| `--status-warning-text` | `#B45309` | `#FCD34D` | Warning foreground |
| `--status-danger-bg` | `#FEF2F2` | `rgba(239,68,68,0.15)` | Failed, Revoked, Suspended, Destructive alert |
| `--status-danger-text` | `#B91C1C` | `#FCA5A5` | Danger foreground |
| `--status-info-bg` | `#F0F9FF` | `rgba(14,165,233,0.15)` | Processing, Draft synced, Info callouts |
| `--status-info-text` | `#0369A1` | `#7DD3FC` | Info foreground |
| `--diff-add-bg` | `#DCFCE7` | `rgba(34,197,94,0.22)` | Module B / Version diff inserted spans |
| `--diff-del-bg` | `#FEE2E2` | `rgba(239,68,68,0.22)` | Module B / Version diff removed spans |
| `--focus-ring` | `#2563EB` | `#60A5FA` | 2px outline + 2px offset on `:focus-visible` |

### 1.3 Data Visualization Series (Recharts — Colorblind-Safe)
1. Series 1 (Primary / Generated): `#2563EB` / `#60A5FA`
2. Series 2 (Sent): `#059669` / `#34D399`
3. Series 3 (Drafts): `#7C3AED` / `#A78BFA`
4. Series 4 (Scheduled): `#D97706` / `#FBBF24`
5. Series 5 (Failed / Alerts): `#DC2626` / `#F87171`

---

## 2. Typography Scale

### 2.1 Font Families
- **UI & Headings (`--font-sans`):** `Inter`, `system-ui`, `-apple-system`, `Segoe UI`, `Roboto`, `sans-serif`.
- **Multilingual Indic Fallbacks:** `Noto Sans Telugu` (Telugu `te`), `Noto Sans Devanagari` (Hindi/Marathi `hi`/`mr`) loaded via Google Fonts / self-hosted subset when needed so translated emails render crisply.
- **Monospace (`--font-mono`):** `JetBrains Mono`, `ui-monospace`, `SFMono-Regular`, `Menlo`, `monospace` (plain-text mode, API IDs, idempotency keys, `{{placeholders}}`).

### 2.2 Type Scale
| Role | Size (`rem` / `px`) | Line Height | Weight | Tracking | Usage |
|---|---|---|---|---|---|
| `display` | `2.75rem` / `44px` (`3rem` desktop) | `1.12` | `700` | `-0.025em` | Public landing hero `<h1>` only |
| `h1` (page) | `1.5rem` / `24px` | `1.3` | `600` | `-0.02em` | Authenticated `PageHeader` title |
| `h2` (section) | `1.125rem` / `18px` | `1.35` | `600` | `-0.015em` | Card group titles, modal titles |
| `h3` (card) | `0.9375rem` / `15px` | `1.4` | `600` | `-0.01em` | Sub-panel headers, email list subjects |
| `body` | `0.875rem` / `14px` | `1.55` | `400` | `0` | Default UI text, tables, inputs |
| `body-prose` | `0.9375rem` / `15px` | `1.65` | `400` | `0` | Email composer canvas, Gmail reader body, legal docs |
| `label` | `0.8125rem` / `13px` | `1.4` | `500` | `0` | Form labels, nav links, button text |
| `caption` | `0.75rem` / `12px` | `1.4` | `400/500` | `0.01em` | Helper text, timestamps, badges |
| `overline` | `0.6875rem` / `11px` | `1.3` | `600` | `0.06em` | Uppercase sidebar group headers |
| `kpi-value` | `1.75rem` / `28px` | `1.15` | `700` | `-0.02em` | KPI figures (always `font-variant-numeric: tabular-nums`) |

---

## 3. Spacing, Sizing, Radius, Shadows & Breakpoints

### 3.1 Spacing Scale (`4px` base grid)
`0 (0px)`, `1 (4px)`, `1.5 (6px)`, `2 (8px)`, `3 (12px)`, `4 (16px)`, `5 (20px)`, `6 (24px)`, `8 (32px)`, `10 (40px)`, `12 (48px)`, `16 (64px)`.
- **Card internal padding:** `16px` compact (`p-4`), `20px–24px` standard (`p-5` / `p-6`).
- **Grid gutters:** `16px` mobile (`gap-4`), `20px–24px` desktop (`gap-5` / `gap-6`).
- **Section vertical gap:** `24px` (`space-y-6`) inside app pages; `64px–96px` on public marketing pages.

### 3.2 Border Radius
| Token | Value | Usage |
|---|---|---|
| `--radius-sm` | `6px` | Small chips, badges, inline code, checkboxes |
| `--radius-md` | `8px` | Buttons, inputs, selects, sidebar links, dropdown items |
| `--radius-lg` | `12px` | Cards, tables, alerts, popovers, toasts |
| `--radius-xl` | `16px` | Modals, onboarding cards, hero preview frames |
| `--radius-full` | `9999px` | Avatars, switch tracks, circular icon buttons (avoid overusing pill shapes on dense text buttons/tags) |

### 3.3 Elevation & Shadows
- **Flat default (cards):** `none` — rely on `1px solid var(--border-default)`.
- `--shadow-xs`: `0 1px 2px rgba(15, 23, 42, 0.05)` (subtle buttons, resting inputs).
- `--shadow-sm`: `0 2px 6px -1px rgba(15, 23, 42, 0.07)` (hovered interactive cards, sticky bars).
- `--shadow-md`: `0 8px 20px -4px rgba(15, 23, 42, 0.12)` (dropdowns, popovers, tooltips).
- `--shadow-lg`: `0 20px 40px -12px rgba(15, 23, 42, 0.22)` (modals, drawers, command palette).
- *Dark mode:* Shadows use higher alpha (`0.40–0.65`) paired with crisp `1px` top/edge borders for separation.

### 3.4 Container Sizes & Breakpoints
- **Breakpoints (Tailwind defaults):** `sm: 640px`, `md: 768px`, `lg: 1024px`, `xl: 1280px`, `2xl: 1536px`.
- **Container presets:** `prose (768px)`, `settings (1024px)`, `default (1280px)`, `wide (1440px)`, `full (100%)`.

---

## 4. Iconography Rules (`lucide-react`)

- **Default Stroke Width:** `1.75` for standard `16px–20px` UI icons; `1.5` for `24px–32px` empty-state icons.
- **Standard Sizes:** `14px` (inline badge), `16px` (buttons, inputs, compact table actions), `18px` (sidebar navigation), `20px` (navbar utility buttons), `32px–40px` (empty states).
- **Accessibility:** Decorative icons paired with text receive `aria-hidden="true"`. Icon-only buttons **must** carry descriptive `aria-label` + tooltip.
- **Consistency:** Never mix filled emoji icons inside chrome/navigation alongside Lucide line icons.

---

## 5. Core Component Specifications (11 Primitives)

### 5.1 Buttons
- **Variants:**
  - `primary`: Solid `--brand-primary`, white text (max 1–2 per viewport).
  - `secondary`: `--bg-surface`, `1px solid --border-strong`, `--text-primary`.
  - `ghost`: Transparent fill, hover `--bg-surface-subtle` (toolbars, table row actions).
  - `danger`: Solid `#DC2626` (destructive confirmation modals only).
  - `danger-outline`: Transparent + red border/text (triggering destructive modal).
  - `link`: Inline text button with underline on hover.
- **Sizes:** `sm (32px, px-3, 13px)`, `md (40px, px-4, 14px)`, `lg (44px, px-5, 14px)`, `icon (32px/36px/40px square)`.
- **States:** `default`, `hover`, `active`, `focus-visible`, `disabled (opacity-50 cursor-not-allowed)`, `loading` (preserves button width, swaps leading icon for subtle spinner, sets `aria-busy="true"`).

### 5.2 Inputs & Form Controls
- **Variants:** Text/Email/Password (with show/hide toggle), Textarea (auto-grow option + char counter), Select / Searchable Combobox, Recipient Chip Input (To/CC/BCC), Segmented 6-digit OTP Input, Checkbox, Radio Card, Switch (`role="switch"`), File Dropzone.
- **Anatomy:** Label (+ optional indicator / required asterisk) → Control (`h-10`, `rounded-md`, `1px solid --border-strong`) → Helper text OR inline error (`--status-danger-text` + alert icon).
- **Error State:** Border switches to danger token, `aria-invalid="true"`, linked via `aria-describedby`.

### 5.3 Cards
- **Variants:**
  - `default`: `--bg-surface`, `1px solid --border-default`, `rounded-lg`.
  - `interactive`: Adds hover border highlight + `--shadow-sm` + crisp focus ring (templates, career scenarios).
  - `subtle`: `--bg-surface-subtle`, flat borderless or hairline border (preview insets, callouts).
  - `kpi`: Compact header label + subtle icon, `tabular-nums` metric value, honest comparative/quota subtext.
  - `danger`: Subtle red-tinted header/border (`Account Deletion` zone).

### 5.4 Modals & Slide-Over Drawers
- Centered modal widths: `sm (400px confirmations)`, `md (540px forms)`, `lg (760px template preview / send review)`.
- Backdrop: `rgba(15, 23, 42, 0.55)` with subtle blur; `Esc` closes (unless active critical mutation).
- Slide-over drawer (`420px–560px` wide) for email quick preview, document extraction inspection, and execution log details.
- Focus trapped inside; `role="dialog" aria-modal="true" aria-labelledby`.

### 5.5 Toast Notifications
- Position: Bottom-right on desktop (`24px` inset), top-center/bottom-center on mobile.
- Variants: `success`, `info`, `warning`, `error`.
- Max stacked simultaneously: `3`. Auto-dismiss `4–5s` for `success`/`info`; sticky (manual dismiss) for actionable `error` toasts. Includes dismiss `×` button and optional single action (e.g., `View`, `Retry`).

### 5.6 Dropdown Menus & Popovers
- Width `180px–280px`, `--bg-surface-elevated`, `1px solid --border-default`, `--shadow-md`, `rounded-lg`, `4px` inner padding.
- Items support leading icon, label, optional shortcut hint (`⌘S`), separator rules, and danger styling for destructive options.
- Keyboard arrow navigation + typeahead + auto viewport collision flipping.

### 5.7 Data Tables
- Bordered `rounded-lg` wrapper with internal `overflow-x-auto`.
- Compact header row (`h-10`, `--bg-surface-subtle`, uppercase or medium `12px` labels, sortable arrows with `aria-sort`).
- Comfortable body rows (`min-h-12`, `1px` bottom divider, subtle row hover, `tabular-nums` on numbers/dates, right-aligned action kebab/buttons).
- Standardized pagination footer: `Showing 1–20 of 143` + page size (`20`/`50`/`100`) + `Prev` / page / `Next`.
- Mobile `<768px`: renders matching card-list representation instead of cramped horizontal tables.

### 5.8 Tabs
- **Underline Tabs:** For page/settings sub-sections and email variant comparisons (`Variant 1`, `Variant 2`, `Variant 3`).
- **Segmented Tabs:** Compact container (`--bg-surface-subtle`, `p-1`, `rounded-md`) for binary/ternary toggles (`Rich Text` / `Plain Text`, `Split` / `Diff`, `7d` / `30d` / `90d`).
- Implements WAI-ARIA `tablist` / `tab` / `tabpanel` with left/right arrow switching.

### 5.9 Empty States
- Centered compact block: muted `36px` Lucide icon inside subtle square/circle tile, concise title (`16px`), 1–2 line helpful guidance (`max-w-sm`), single primary CTA (+ optional secondary link). Never blames the user.

### 5.10 Loading Skeletons
- Layout-matched placeholder blocks using `--bg-surface-subtle` with gentle pulse (disabled under `prefers-reduced-motion`).
- Always mirrors the target shape (KPI row, card grid, table rows, split output paragraphs) to avoid Cumulative Layout Shift (`CLS < 0.05`).

### 5.11 Error States
- **Inline Banner:** Soft danger surface + icon + human-readable explanation + actionable button (`Retry`, `Reconnect Gmail`, `Upgrade Plan`).
- **Full-Panel / Page Fallback:** Centered card for failed route fetch, `403 Forbidden`, `404 Not Found`, or React ErrorBoundary crash. Displays optional support correlation `request_id` — **never** stack traces or raw server exceptions.

---

## 6. Status Badge & Chip Policy

- Prefer compact rounded-rect badges (`rounded-sm`, `px-2 py-0.5`, `12px`, `font-medium`) over oversized pill bloat.
- Pair status tint with a small icon or crisp semantic text (`Draft`, `Synced`, `Scheduled`, `Sending`, `Sent`, `Failed`, `Canceled`, `Active`, `Reconnect Needed`).
- Limit to `<= 2` badges per list item/card so tables remain effortless to scan.
