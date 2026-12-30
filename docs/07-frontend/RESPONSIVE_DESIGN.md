# MailGenius AI — Responsive Design Specification (Phase 07)

**Status:** `[UPDATED — PHASE 07]`

---

## 1. Breakpoint Strategy

| Viewport Tier | Width | Sidebar Behavior | Navbar Behavior | Grid Columns (Overview / Modules) |
|---|---|---|---|---|
| **Mobile** | `< 640px` (`< sm`) | Hidden off-canvas; opens as slide-over drawer via `Menu` button with backdrop, `Esc`, and auto-close on route navigation. | Mobile menu button, compact `BrandMark`, icon-only search trigger, utility icons, compact `UserMenu`. | `1` column cards; horizontal scroll on sub-navigation tab bars (`overflow-x-auto`). |
| **Tablet** | `640px – 1023px` (`sm`–`md`) | Slide-over drawer until `lg` (`1024px`). | Live breadcrumbs (`md+`), search input trigger (`md+`), full utility controls. | `2` column overview & quick-action grids. |
| **Desktop** | `1024px – 1279px` (`lg`) | Persistent left sidebar (`252px` expanded / `68px` collapsed with portal tooltips), independent scroll region. | Desktop sidebar toggle, breadcrumbs, `w-56` search bar, full utility cluster + `UserMenu`. | `2`–`3` column grids; 12-column split on Dashboard (`7/5`) and Help (`5/7`). |
| **Wide Desktop** | `>= 1280px` (`xl+`) | Persistent left sidebar with comfortable breathing room. | `w-72` global search bar, full breadcrumbs. | `3` column overview metrics; `4` column quick actions. |

---

## 2. Overflow & Scroll Safety

- Root application shell uses `h-dvh w-full overflow-hidden` so page scrolling never drags the sidebar or top navbar off-screen.
- Every flex row uses `min-w-0` and `truncate` / `whitespace-nowrap` on narrow labels to prevent horizontal overflow or overlapping controls.
- Sub-navigation tabs (`EmailWorkspacePage`, `AiToolsPage`, `TemplatesPage`, `AutomationPage`, `AnalyticsPage`, `RecentActivity`) wrap in `overflow-x-auto` containers for clean touch scrolling on narrow viewports.
- Dropdowns, modals, and collapsed sidebar tooltips render in elevated layers without clipping inside scroll containers.

---

## 3. Manual Browser Verification Note

Because headless Chromium / Playwright is not installed in the build container, responsive layout guards are verified via CSS architecture, Vitest DOM landmark/scroll-region tests, and Vite production build; visual pixel inspection across 375px / 768px / 1024px / 1440px viewports should be run in a local browser.
