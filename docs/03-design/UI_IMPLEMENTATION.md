# MailGenius AI — Frontend UI Implementation Guide

**Status:** `[IMPLEMENTED — PHASE 04]`  
**Framework:** React `19.0.1` (JavaScript / JSX only — `0` `.ts`/`.tsx` files), Vite `8.3.0`, Tailwind CSS `v4.3.3`, React Router `7.5.0`, Lucide React `0.546.0`  
**Cross-References:** [`DESIGN_SYSTEM.md`](./DESIGN_SYSTEM.md) | [`UI_UX_SPECIFICATION.md`](./UI_UX_SPECIFICATION.md) | [`../PHASE_4_FRONTEND.md`](../PHASE_4_FRONTEND.md)

---

## 1. Design System Architecture

Styles live in `src/styles/` and are loaded once through `src/styles/index.css`:

| File | Responsibility |
|---|---|
| `src/styles/index.css` | Loads `@import 'tailwindcss';`, defines `@custom-variant dark (&:where(.dark, .dark *));`, and imports the modular stylesheets. |
| `src/styles/tokens.css` | Typography families (`Plus Jakarta Sans`, `Public Sans`, `JetBrains Mono`), type scale, 4px spacing tokens, border radius scale, control heights (`32px`/`40px`/`44px`), icon sizes, shell dimensions (`56px` navbar, `252px` open / `68px` collapsed sidebar, `280px` mobile drawer), container widths, motion timings (`120ms`/`180ms`), and z-index layers. |
| `src/styles/themes.css` | Semantic Light (`:root`) and Dark (`.dark`) color tokens, overlay backdrops, scrollbar thumbs, and elevation shadows. Preserves Phase 2 legacy variable aliases (`--bg-canvas`, `--bg-surface`, etc.). |
| `src/styles/globals.css` | Base body typography, heading font + `text-wrap: balance`, `:focus-visible` 2px focus ring, dark-mode optical letter-spacing compensation, and `@media (prefers-reduced-motion: reduce)` handling. |
| `src/styles/utilities.css` | Typography utilities (`.text-display`, `.text-page-title`, `.text-section-title`, `.text-card-title`, `.font-code`), thin isolated scrollbar styling (`.mg-scroll-region`), and `.mg-skip-link`. |

---

## 2. Theme Behavior & Flash Prevention

- **Provider:** `src/context/ThemeContext.jsx` (consumed via `src/hooks/useTheme.js`).
- **Modes:** `'light'`, `'dark'`, and `'system'` (subscribes to `prefers-color-scheme: dark` media query changes).
- **Persistence:** Stores **only** the non-sensitive key `mg_theme` in `localStorage`. Zero authentication tokens or credentials are stored in `localStorage`.
- **Pre-Paint Anti-Flash Bootstrap:** A compact inline script in `index.html` resolves `mg_theme` before first paint, toggling `.dark`, `data-theme`, and `style.colorScheme` on `<html>`.
- **Tailwind v4 Class Mode:** `@custom-variant dark (&:where(.dark, .dark *));` guarantees `.dark` overrides OS preference cleanly with zero `!important` inversion hacks.

---

## 3. Application Layout Shells

### 3.1 `AppShell` (`/app/*`)
Implemented in `src/components/layout/AppShell/`:
- **`AppShell.jsx`:** Viewport-locked container (`h-dvh w-full flex flex-col overflow-hidden`).
- **`Navbar.jsx`:** Fixed-height `56px` (`h-[var(--navbar-height)] shrink-0`) global header containing:
  - Mobile drawer button (`<1024px`) / Desktop collapse toggle (`>=1024px`)
  - MailGenius AI `BrandMark` and single-line wordmark
  - Quick route search trigger (`⌘K` / `Ctrl+K`) opening `QuickSearchModal` (local route navigation only — no fake backend search API)
  - 1-click Light/Dark theme toggle button
  - Notifications popover (`Dropdown` with honest empty state — no fake alerts)
  - Neutral `Guest view` avatar & account menu (`Profile`, `Settings`, `Subscription`, `Light/Dark/Auto` theme buttons, `Sign in placeholder`, `Public landing page`)
- **`Sidebar.jsx`:** Persistent desktop collapsible sidebar (`252px` open / `68px` collapsed, persisted in `mg_sidebar_collapsed`) plus off-canvas mobile/tablet slide-over drawer (`280px` wide). Organized into 7 logical groups (`Overview`, `AI Writing`, `Email`, `Library`, `Productivity`, `Insights`, `Account`) covering 21 routes. When collapsed, each icon displays a portal-rendered `Tooltip` (`side="right"`) so tooltips never clip inside `overflow-y: auto`.
- **`MainContent.jsx`:** Flex-fill independent scroll pane (`flex-1 min-w-0 h-full overflow-y-auto mg-scroll-region`) that resets `scrollTop = 0` on route transitions.

### 3.2 `PublicLayout` (`/`, `/features`, `/pricing`, `/about`, `/contact`, `/roadmap`)
- Enforces the crisp 3-zone top bar contract (`Brand` — `4 single-line links` — `1 primary CTA`).
- Responsive mobile drawer menu (`<768px`) with Escape/route-change close.
- Quiet single-row footer with roadmap/auth links and theme toggle.
- `src/components/RootLayout.jsx` is preserved as a thin wrapper delegating to `PublicLayout`.

### 3.3 `AuthLayout` (`/register`, `/login`, `/verify-email`, `/forgot-password`, `/reset-password`)
- Centered `440px` card frame with return link, theme toggle, brand mark, and honest Phase 05 deferral footer.

---

## 4. Independent Scroll Architecture

```text
div.h-dvh.overflow-hidden.flex.flex-col
├── header.h-14.shrink-0                         (Stationary global navbar — never scrolls)
└── div.flex-1.min-h-0.flex.overflow-hidden
    ├── aside.h-full.shrink-0.flex.flex-col      (Desktop sidebar)
    │   ├── div.shrink-0                         (Pinned Generate Email CTA)
    │   ├── nav.flex-1.min-h-0.overflow-y-auto   (data-scroll-region="sidebar" — independent scroll)
    │   └── div.shrink-0                         (Pinned Phase 04 footer link)
    └── main.flex-1.min-w-0.h-full.overflow-y-auto (data-scroll-region="main" — independent scroll)
```

Key invariants:
- `min-h-0` on the flex row and sidebar `<nav>` ensures flex children shrink below intrinsic content height so their own scrollbars engage instead of expanding the document body.
- `overscroll-behavior: contain` (`.mg-scroll-region`) stops scroll chaining between the sidebar and the main workspace pane.
- Document root applies `overflow-x: clip` preventing unintended horizontal scrollbars.

---

## 5. Complete Component Inventory (`src/components/ui/`)

| Component | Key Variants / Features | Primary Usage |
|---|---|---|
| `Avatar` | `xs`/`sm`/`md`/`lg`/`xl`, initials fallback, `referrerPolicy="no-referrer"`, image error fallback | `Navbar`, `SettingsPage` |
| `Badge` | `neutral`, `brand`, `success`, `warning`, `error`, `info`, optional icon, compact `rounded-sm` | `DashboardPage`, `FeaturePlaceholderPage`, `RoadmapPage`, `AuthPlaceholderPage`, `SettingsPage` |
| `BrandMark` | Inline geometric SVG envelope monogram (`sm`/`md`/`lg`) | `Navbar`, `Sidebar`, `PublicLayout`, `AuthLayout` |
| `Breadcrumbs` | Semantic `<nav aria-label="Breadcrumb"><ol>`, `aria-current="page"` | `PageHeader` across all pages |
| `Button` | `primary`, `secondary`, `outline`, `ghost`, `destructive`, `destructive-outline`; sizes `sm`/`md`/`lg`/`icon*`; `loading`, `disabled`, `to`/`href` | All pages, `Dialog`, `Modal`, `PublicLayout`, `ErrorState` |
| `Card` | `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`; `default`/`subtle`/`interactive`/`danger` | `DashboardPage`, `SettingsPage`, `HomePage`, placeholders |
| `Checkbox` | Native accessible checkbox + description + focus-visible ring | `SettingsPage` workbench |
| `Dialog` | Confirmation dialog wrapping `Modal`; focuses Cancel first for destructive intents | `SettingsPage` reset defaults dialog |
| `Divider` | Horizontal hairline (with optional centered label) and vertical separator | `DashboardPage`, `FeaturePlaceholderPage`, `AuthPlaceholderPage`, `SettingsPage` |
| `Dropdown` | `Dropdown`, `DropdownItem`, `DropdownLabel`, `DropdownSeparator`; `menu`/`dialog` roles, click-outside, Esc, ArrowUp/Down/Home/End | `Navbar` (notifications + account menu) |
| `EmptyState` | Compact/standard centered empty state with icon tile, title, guidance, actions | `DashboardPage`, `Navbar` notifications, `QuickSearchModal`, `FeaturePlaceholderPage`, `SettingsPage` |
| `ErrorState` | `inline` banner & `panel` fallback with optional correlation `requestId` & retry action | `ErrorBoundary`, `SettingsPage` |
| `Input` | `text`, `email`, `password` (show/hide toggle), `search` (icon + clear button), inline errors (`aria-invalid` + `aria-describedby`) | `SettingsPage`, `AuthPlaceholderPage`, `PublicPlaceholderPage` (`/contact`) |
| `Modal` | Portal-rendered, `role="dialog" aria-modal="true"`, focus trap, focus restoration, Esc & backdrop dismiss (`sm`/`md`/`lg`) | `QuickSearchModal`, `DashboardPage`, `Dialog`, `SettingsPage` |
| `Progress` | Accessible `role="progressbar"` with tabular `valueText` & semantic tone | `DashboardPage`, `SettingsPage` |
| `RadioGroup` | `list` and `card` variants, 1/2/3 columns, `role="radiogroup"` | `SettingsPage` theme selector |
| `Select` | Accessible styled native `<select>` with custom chevron, helper, and error state | `SettingsPage` workbench |
| `Skeleton` | Layout-matched pulsing block (honors `prefers-reduced-motion`) | `PageLoader`, `SettingsPage` |
| `Spinner` | `xs`/`sm`/`md`/`lg`, `role="status"` + screen-reader label | `Button` loading state, `SettingsPage` |
| `Switch` | `role="switch"`, `aria-checked`, compositor-only thumb `translate-x` | `SettingsPage` sidebar toggle & workbench |
| `Tabs` | WAI-ARIA `tablist`/`tab`/`tabpanel`, `underline` & `segmented` variants, Left/Right/Home/End keys | `DashboardPage` activity, `SettingsPage` |
| `Textarea` | Multi-line input with optional tabular `maxLength` character counter | `SettingsPage`, `PublicPlaceholderPage` (`/contact`) |
| `ToastViewport` | Portal-rendered stack (max 3), auto-dismiss `info`/`success`, sticky `error`, `aria-live="polite"` | `ToastProvider` (global) |
| `Tooltip` | Portal-rendered viewport-positioned tooltip (`top`/`bottom`/`right`) for hover & focus | `Navbar` utility buttons, collapsed `Sidebar` icons |

Additional layout helpers (`src/components/layout/`): `PageContainer`, `PageHeader`, `SectionHeader`, `ResponsiveGrid`, `PageLoader`, `ErrorBoundary`.

---

## 6. Responsive & Accessibility Highlights

- **Breakpoints:** Mobile (`<640px`), Tablet (`640px–1023px`, off-canvas sidebar drawer), Laptop (`1024px–1279px`, collapsible sidebar), Desktop (`1280px+`, full multi-column layout).
- **Sticky Mobile Cap:** Global navbar is `56px` tall (`~6.6%` of an `844px` mobile viewport).
- **WCAG 2.2 AA Measures:**
  - Skip-to-main-content link on every layout (`PublicLayout`, `AuthLayout`, `AppShell`).
  - Landmarks: `<header>`, labeled `<nav>`, `<main id="main-content">`, `<footer>`, `<aside>`.
  - Programmatic `document.title` sync via `useDocumentTitle`.
  - Color contrast >= `4.5:1` on primary text, muted text (`#596678` light / `#94A3B8` dark), and primary buttons (`#FFFFFF` on `#2563EB` = `5.17:1` in both themes).
  - Status always paired with explicit text labels (and icons where appropriate), never color alone.
  - Full `prefers-reduced-motion: reduce` attenuation.
