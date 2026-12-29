# AdminCN

## 1. Context and Goals

**Design intent:** Deliver a clean, functional, token-driven dark-first interface system for AdminCN that keeps high-density operator workflows keyboard-first, WCAG 2.2 AA accessible, and visually uniform across the shell, dashboard, terminal/code surfaces, and marketing surface.

- **Product / brand:** AdminCN (applied across Prakalp workspaces and marketing site)
- **Reference URL:** https://shadcn-nextjs-admincn-admin-template.vercel.app/dashboard/finance
- **Audience:** Authenticated users and operators
- **Product surface:** Marketing site, authenticated operator dashboard shell, and terminal/command surfaces
- **Visual style:** Clean, functional, implementation-oriented
- **Known page component density (finance reference):** buttons (`88`), links (`44`), cards (`34`), inputs (`9`), lists (`8`), navigation (`2`), tables (`1`)
- **Non-negotiable rule syntax:** Mandatory rules use **must**; recommendations use **should**.

---

## 2. Design Tokens and Foundations

All implementation rules **must** reference semantic tokens below instead of raw color literals. Raw definitions live exclusively in [frontend/app/globals.css](frontend/app/globals.css).

### 2.1 Typography

| Token | Value | Usage |
| --- | --- | --- |
| `font.family.primary` | `Geist` | Primary UI and tabular numeric typeface |
| `font.family.stack` | `Geist, Geist Fallback` | System stack with `ui-sans-serif, system-ui, sans-serif` fallback |
| `font.size.xs` | `12px` | Badges, helper copy, table metadata, kbd hints, compact timestamps |
| `font.size.sm` | `14px` | Base body text, controls, nav items, table cells (`font.size.base`) |
| `font.size.md` | `16px` | Card titles, dialog headers, compact section headings |
| `font.size.lg` | `18px` | Page section headings, primary KPI emphasis |
| `font.weight.base` | `400` | Body copy, input values, descriptions |
| `font.lineHeight.base` | `20px` | Default body line height |

- Operators viewing financial/numeric metrics, IDs, or audit payloads **must** render numerals with `font-variant-numeric: tabular-nums`.
- Monospace/terminal surfaces (`CodeBlock`, `Kbd`, log identifiers) **should** preserve `tabular-nums` alignment and horizontal scroll rather than wrapping structured keys.

### 2.2 Color Tokens (Semantic Foundation)

| Semantic Token | Dark Value (Reference Canonical) | CSS Variable | Role |
| --- | --- | --- | --- |
| `color.surface.base` | `#000000` | `--surface-base` / `--background` | Root viewport and shell inset canvas |
| `color.surface.raised` | `lab(7.78201 -0.0000149012 0)` | `--surface-raised` / `--card` / `--popover` / `--sidebar` | Cards, floating header, floating sidebar, dialogs, terminal frames |
| `color.surface.strong` | `lab(90.952 0 -0.0000119209)` | `--surface-strong` / `--primary` / `--sidebar-primary` | High-contrast inverted primary buttons, active primary fills |
| `color.surface.muted` | `oklab(0.999998 -0.00000980496 0.0000234246 / 0.045)` | `--surface-muted` / `--muted` | Subtle hover washes, bar tracks, pill fills, secondary terminal headers |
| `color.text.primary` | `lab(98.26 0 0)` | `--text-primary` / `--foreground` | Primary headings, labels, active controls, numeric figures |
| `color.text.secondary` | `lab(66.128 -0.0000298023 0.0000119209)` | `--text-secondary` / `--muted-foreground` | Descriptions, table headers, captions, shortcut hints |
| `color.border.default` | `lab(100 0 0 / 0.1)` | `--border-default` / `--border` / `--sidebar-border` | Hairline dividers, card frames, header/sidebar outlines |
| `color.border.strong` | `lab(100 0 0 / 0.15)` | `--border-strong` / `--input` | Interactive inputs, focused card edges, secondary button outlines |
| `color.focus.ring` | `oklab(0.555999 -0.00000530481 0.000012964 / 0.5)` | `--focus-ring` / `--ring` / `--sidebar-ring` | Keyboard `focus-visible` ring (3px) |

Light mode mirrors every semantic token with inverted lightness (`:root` in `globals.css`) so components remain legible whenever users toggle color mode.

### 2.3 Spacing Scale

| Token | Value | Primary Application |
| --- | --- | --- |
| `space.1` | `8px` | Compact control gaps, icon-to-label spacing, tight stacked metadata |
| `space.2` | `10px` | Dense toolbar spacing, segmented controls, compact table padding |
| `space.3` | `12px` | Header vertical offset, sidebar group padding, card header sub-gaps |
| `space.4` | `16px` | Standard card horizontal/vertical padding, mobile shell gutter, grid gap |
| `space.5` | `24px` | Desktop shell gutter, major section separation, dialog padding |

Component implementations **must** align spacing to `space.1`–`space.5` and **must not** introduce arbitrary one-off spacing values for standard layout rhythm.

### 2.4 Radius Scale

| Token | Value | CSS Variable | Application |
| --- | --- | --- | --- |
| `radius.xs` | `4px` | `--radius-xs` | Micro chips, inline chart bars, checkboxes, skeleton ticks |
| `radius.sm` | `8px` | `--radius-sm` / `--radius-md` (via base `--radius`) | Buttons, inputs, sidebar menu buttons, selects, dropdowns |
| `radius.md` | `14px` | `--radius-token-md` / `--radius-xl` (via base `--radius`) | Cards, floating header, floating sidebar, dialogs, terminal frames |
| `radius.lg` | `29826200px` | `--radius-token-lg` / `--radius-pill` | Avatars, presence dots, full-pill status badges, circular icon buttons |

### 2.5 Elevation (Shadow) Tokens

| Token | Canonical Value | CSS Variable | Usage |
| --- | --- | --- | --- |
| `shadow.1` | `rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0.05) 0px 1px 2px 0px` | `--shadow-1` / `--shadow-xs` | Default buttons, cards, inputs, floating header |
| `shadow.2` | `rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, oklab(0.984998 -0.00000956654 0.0000230074 / 0.1) 0px 0px 0px 1px, rgba(0, 0, 0, 0.05) 0px 1px 2px 0px` | `--shadow-2` / `--shadow-sm` | Floating sidebar shell, hovered cards, raised popovers |
| `shadow.3` | `oklab(0.921998 -0.00000908971 0.0000215769 / 0.138345) 0px 0px 0px 5.16993px` | `--shadow-3` | Active chart dot halos, subtle emphasis rings |
| `shadow.4` | `rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, rgba(0, 0, 0, 0) 0px 0px 0px 0px, lab(7.78201 -0.0000149012 0) 0px 0px 0px 2px, rgba(0, 0, 0, 0) 0px 0px 0px 0px` | `--shadow-4` | Cutout rings for presence dots and overlapping avatars on `color.surface.raised` |

### 2.6 Motion Tokens

| Token | Value | CSS Variable | Usage |
| --- | --- | --- | --- |
| `motion.duration.instant` | `150ms` | `--motion-instant` | Hover, active press, focus-visible ring, icon color shifts |
| `motion.duration.fast` | `300ms` | `--motion-fast` | Sidebar collapse/expand, drawer/dialog transitions, layout shifts |
| `motion.duration.normal` | `400ms` | `--motion-normal` | Chart reveal, view transitions, staggered entrance motion |

- All non-essential animations **must** respect `prefers-reduced-motion: reduce`.

---

## 3. Component-Level Rules

Every component family **must** implement all seven states: **default**, **hover**, **focus-visible**, **active**, **disabled**, **loading**, and **error**.

### 3.1 Shell Architecture (`DashboardLayout`, `DashboardSidebar`, `DashboardHeader`, `DashboardPageHeader`)

- **Anatomy:** Dual-navigation shell (`navigation (2)`: collapsible floating left `Sidebar` + sticky floating top `Header`) wrapping `SidebarInset` (`color.surface.base`), optional `DashboardPageHeader`, and responsive `@container/main` content grid.
- **Tokens:**
  - Sidebar container: `color.surface.raised`, `color.border.default`, `radius.md`, `shadow.2`, `space.3` internal group spacing, `motion.duration.fast` collapse transition.
  - Header bar: sticky `top: space.3`, height `56px`, `color.surface.raised` (translucent backdrop blur), `color.border.default`, `radius.md`, `shadow.1`, horizontal gutter `space.4` (mobile) / `space.5` (desktop).
  - Content wrapper: vertical gap `space.5`, padding `space.4` (mobile) / `space.5` (desktop).
- **Variants:** Sidebar `floating` (default), `inset`, `sidebar`; collapse modes `default`, `icon`, `full`; content width `full` (default) or `compact` (`max-w-7xl`).
- **Required states:**
  - *default:* Calm hairline separation; active sidebar item highlighted via `color.surface.muted` fill, `color.border.strong` border, `color.text.primary` label, and `aria-current="page"`.
  - *hover:* Subtle `color.surface.muted` background shift over `motion.duration.instant`.
  - *focus-visible:* `3px` ring using `color.focus.ring`; **must** never be clipped or obscured by sticky headers.
  - *active:* Pressed feedback (`scale(0.98)` or intensified `color.surface.muted`) on interactive header triggers and nav buttons.
  - *disabled:* Reduced opacity (`0.5`), `pointer-events: none`, `aria-disabled="true"`.
  - *loading:* Sidebar suspense fallback with centered spinner; refresh trigger spins icon and sets `aria-busy="true"`; page shell renders `LoadingState` skeletons matching layout geometry.
  - *error:* Non-fatal header fetch failures degrade gracefully without crashing the shell; page-level errors render `ErrorState` with explicit Retry action.
- **Keyboard / Pointer / Touch:**
  - `Cmd/Ctrl + B` toggles sidebar collapse; `Cmd/Ctrl + K` opens Command Palette terminal.
  - `Tab` traverses skip-friendly order: Sidebar trigger → Search `⌘K` → Refresh → Notifications → Theme toggle → Customizer → User menu.
  - Touch drawer (`< 768px`) opens as a `Sheet` with `288px` max width constrained to viewport.
- **Responsive & Edge Cases:**
  - On narrow screens, command search collapses to an icon button with `aria-label`, user name/email truncate cleanly (`truncate` + `min-w-0`), and header stays single-line with zero horizontal overflow.

### 3.2 Terminal, Command & Code Surfaces (`CommandDialog`, `CodeBlock`)

- **Anatomy:**
  - `CommandDialog`: Keyboard-first operator launcher with search input (`color.border.default` bottom divider), grouped results list, shortcut hints (`Kbd`), and empty state.
  - `CodeBlock`: Framed operator terminal/JSON viewer with optional header bar (title, language badge, copy action) and scrollable `<pre><code>` viewport.
- **Tokens:** `color.surface.raised` body, `color.surface.muted` header strip, `color.border.default` frame, `radius.md` outer frame, `radius.sm` internal items, `space.3`/`space.4` padding, `font.size.xs`–`font.size.sm` tabular numerals.
- **Variants:** Default plain output block, titled terminal block (with language pill & copy button), compact inline modal payload (`max-h-48`).
- **Required states:**
  - *default:* High-contrast `color.text.primary` content on `color.surface.raised` inside `color.border.default`.
  - *hover:* Copy button and command rows shift to `color.surface.muted`.
  - *focus-visible:* Scrollable `<pre>` **must** accept keyboard focus (`tabIndex={0}`) and display `color.focus.ring`; command items indicate focus via `color.surface.muted` + ring.
  - *active:* Copy button swaps icon/label to `"Copied"` confirmation for `2000ms`.
  - *disabled:* Copy button disabled when `code` is empty or clipboard unavailable; shows non-destructive fallback.
  - *loading:* Skeleton lines inside the terminal body (`aria-busy="true"`).
  - *error:* Failed clipboard copy or empty payload renders an explicit inline message rather than silent failure.
- **Keyboard / Pointer / Touch:** `ArrowUp`/`ArrowDown` navigate command items, `Enter` executes, `Escape` closes dialog; horizontal scroll works via pointer drag, touch swipe, and arrow keys on focused `<pre>`.
- **Long Content / Overflow / Empty:** Long unbroken JSON strings/tokens **must** scroll horizontally inside `overflow-x-auto` without widening parent dialogs or cards; empty payloads **must** render an explicit empty state string (e.g., `"No output available."`).

### 3.3 Buttons (`Button`)

- **Anatomy:** Optional leading icon (`16px`) + concise verb-first label + optional trailing icon or spinner.
- **Variants:** `default` (`color.surface.strong` fill with high-contrast foreground), `outline` (`color.border.strong` border), `secondary` (`color.surface.muted`), `ghost` (transparent until hover), `destructive` (semantic error fill), `link` (underline on hover).
- **Tokens:** `radius.sm` (`8px`), `font.size.sm` (`14px`) / `font.size.xs` (`12px` compact), `space.1` (`8px`) icon gap, `motion.duration.instant` (`150ms`), `shadow.1` on filled/outline controls.
- **Required states:** default, hover (`90%` fill or `color.surface.muted`), focus-visible (`3px` `color.focus.ring`), active (`scale(0.98)`), disabled (`opacity: 0.5`, `pointer-events: none`), loading (`disabled` + `Spinner` + `aria-busy="true"`), error (`aria-invalid="true"` destructive ring).
- **Keyboard / Pointer / Touch:** Activates on `Enter` and `Space`; minimum visual control height `32px` (`sm`) / `36px` (`default`) / `40px` (`lg`), recommended touch target `>= 44×44px` on mobile toolbars.
- **Overflow:** Labels **must** remain concise (1–3 words) and truncate gracefully in constrained flex rows without pushing sibling controls off-screen.

### 3.4 Links (`Link`, Nav Items)

- **Anatomy:** Icon (optional) + descriptive text label (never `"Click here"` or `"Read more"`).
- **Tokens:** `font.size.sm` (`14px`), `color.text.primary` / `color.text.secondary`, `radius.sm`, `motion.duration.instant`.
- **Required states:** default, hover (color brighten + subtle underline on prose links or `color.surface.muted` fill on nav links), focus-visible (`3px` `color.focus.ring`), active (`aria-current="page"` for current route), disabled (rendered as non-interactive element with `aria-disabled="true"`), loading (route progress indicator), error (404/fallback banner when route unavailable).
- **Keyboard / Pointer / Touch:** Activates via `Enter`; middle-click/new-tab preserved via native `<a href>`.

### 3.5 Cards & KPI Surfaces (`Card`, `DashboardStatCard`, `WireframeCard`, `AdmincnOverviewGrid`)

- **Anatomy:** Header (`CardTitle`, `CardDescription`, optional `CardAction`), content body (KPI tabular figure, trend `Badge`, chart, or list), optional footer.
- **Tokens:** `color.surface.raised`, `color.border.default`, `radius.md` (`14px`), `shadow.1` resting / `shadow.2` hover on interactive cards, `space.4`–`space.5` internal padding, `space.4` grid gap.
- **Variants:** Metric KPI card (6-up responsive grid), mini-chart card, split report card (8-col + 4-col), wireframe group card.
- **Required states:** default, hover (border escalates toward `color.border.strong` or `shadow.2` when interactive), focus-visible (interactive card links show `color.focus.ring`), active (pressed border/fill when clickable), disabled (`opacity: 0.5`), loading (`Skeleton` blocks matching exact card height), error (scoped inline `ErrorState` with retry without collapsing sibling cards).
- **Responsive & Overflow:** Grid cascades `1 col (mobile) → 2 cols (sm) → 3 cols (lg) → 6 cols (xl)` for KPI density; long subtitles wrap cleanly (no silent truncation of critical meaning); chart tooltips use `color.surface.raised` + `color.border.default` + `radius.sm`.

### 3.6 Inputs, Search & Selects (`Input`, `InputGroup`, `Select`)

- **Anatomy:** Visible label (`FieldLabel`) + input frame (`color.border.strong`, `color.surface.raised`) + optional leading/trailing addon + helper or error text (`aria-describedby`).
- **Tokens:** `radius.sm` (`8px`), `space.3` horizontal padding, `height: 36px`, `font.size.sm` on desktop / `16px` on mobile touch (prevents iOS zoom), `shadow.1`, `motion.duration.instant`.
- **Required states:** default, hover (`color.border.strong`), focus-visible (`3px` `color.focus.ring`), active (caret visible, live clear button appears when non-empty), disabled (`opacity: 0.5`, `cursor: not-allowed`), loading (trailing spinner inside `InputGroupAddon`), error (`aria-invalid="true"`, destructive border & ring, linked error message).
- **Keyboard / Pointer / Touch:** `Tab` navigates sequentially; `Select` supports `ArrowUp`/`ArrowDown`, `Home`/`End`, `Enter`, `Escape`; clear button reachable by keyboard with descriptive `aria-label`.

### 3.7 Lists & Activity Items (`ItemGroup`, `Item`, Notifications)

- **Anatomy:** Leading icon/avatar + `ItemTitle` + `ItemDescription` + trailing metadata/badge, separated by `color.border.default` hairlines.
- **Tokens:** `space.2`–`space.3` row padding, `font.size.xs`–`font.size.sm`, `color.surface.muted` unread/hover tint, `radius.sm` on standalone rows.
- **Required states:** default, hover (`color.surface.muted`), focus-visible (`color.focus.ring`), active (unread dot clears on click/Enter), disabled (`opacity: 0.5`), loading (skeleton rows), error (inline alert with retry).
- **Empty & Overflow:** Empty collections **must** render `EmptyState` with icon, concise title, and optional next action; long titles **must** truncate with `min-w-0 truncate` while badges stay `shrink-0`.

### 3.8 Data Tables (`DataTable`, `Table`)

- **Anatomy:** Toolbar (global/column search, filters, export, column visibility) + `overflow-x-auto` framed table (`color.surface.raised`, `color.border.default`, `radius.md`) + pagination footer (`start–end of total`, rows-per-page select, previous/page/next).
- **Tokens:** Header height `40px` (`color.text.secondary`, `font.size.xs`–`font.size.sm`), cell padding `space.1`–`space.2`, row divider `color.border.default`, numeric columns `tabular-nums`.
- **Required states:** default, hover (`color.surface.muted` row wash), focus-visible (focus ring on sort/checkbox/pagination/clickable rows), active (`data-state="selected"` tint using `color.surface.muted`), disabled (previous/next disabled with `aria-disabled="true"`), loading (skeleton rows preserving column count), error (inline `ErrorState` inside table container with retry).
- **Responsive & Empty:** Tables **must** stay wrapped in `overflow-x-auto` so narrow viewports scroll the table instead of the document body; zero-match results **must** render `EmptyState` spanning all columns.

---

## 4. Accessibility Requirements and Testable Acceptance Criteria

Target: **WCAG 2.2 AA** across all surfaces.

| Check ID | Requirement (Must) | Pass / Fail Test |
| --- | --- | --- |
| A11Y-01 | Primary text on `color.surface.base` and `color.surface.raised` **must** achieve ≥ 4.5:1 contrast; secondary text **must** achieve ≥ 4.5:1 for normal text (≥ 3:1 large text/UI). | Measure rendered computed colors in DevTools/Lighthouse contrast audit; pass if zero failures on text and icons. |
| A11Y-02 | Every interactive control (buttons, links, inputs, triggers, scrollable `CodeBlock`, table pagination) **must** show a visible `focus-visible` indicator using `color.focus.ring`. | Tab through Header → Sidebar → Main → Footer → Modal; pass if focus ring is visible on 100% of stops and never clipped. |
| A11Y-03 | All interactive workflows **must** operate without a pointer. | Toggle sidebar (`Cmd/Ctrl+B`), launch Command Palette (`Cmd/Ctrl+K`), search, switch tabs, open/close dialogs (`Escape`), copy code; pass if all complete via keyboard. |
| A11Y-04 | Icon-only buttons **must** expose accessible names (`aria-label` or `sr-only`). | Query `button:not([aria-label])` without visible text; pass if count is `0`. |
| A11Y-05 | Active sidebar route links **must** set `aria-current="page"`. | Inspect active nav link DOM; pass if exactly one active view link exposes `aria-current="page"`. |
| A11Y-06 | Loading regions **must** declare `aria-busy="true"` and errors **must** use semantic alert roles (`role="alert"` / destructive `Alert`). | Trigger loading and error states; pass if screen-reader attributes are present. |
| A11Y-07 | Motion **must** respect `prefers-reduced-motion: reduce`. | Enable reduced motion in OS/DevTools; pass if decorative animations stop and transitions degrade cleanly. |
| A11Y-08 | Viewport reflow **must** pass at `320px` CSS width with zero horizontal page scroll (excluding explicitly scrollable data tables/code blocks). | Check `document.documentElement.scrollWidth <= window.innerWidth` at `320px`, `768px`, `1024px`, `1440px`. |

---

## 5. Content and Tone Standards

Writing **must** be concise, confident, and implementation-focused.

| Context | Do | Don't |
| --- | --- | --- |
| Primary action button | `Save Changes`, `Assign Guide`, `Copy JSON` | `Submit`, `Click Here`, `OK` |
| Empty state | `No audit logs match this filter. Clear filters to view recent activity.` | `Nothing here!` |
| Error state | `Request failed (500) on /admin/users: check backend logs and retry.` | `Something went wrong.` |
| Shortcut hint | `Search workspace (⌘K)` | `Search...` |
| Destructive confirmation | `Revoke faculty access for this user?` | `Are you sure?` |

---

## 6. Anti-Patterns and Migration Notes

### Prohibited Implementations
- **Must not** hardcode raw hex or `rgba(...)` colors inside component styling when a semantic token (`--surface-*`, `--border-*`, `--text-*`, `--focus-ring`, `--chart-*`) exists.
- **Must not** suppress focus outlines (`outline-none`) without pairing a visible `focus-visible:ring-*` state.
- **Must not** use `overflow-x: hidden` on ancestors of `position: sticky` elements (use `overflow-x-clip`).
- **Must not** silently truncate critical prose/descriptions with `truncate` unless full text is accessible or secondary metadata.
- **Must not** mix arbitrary radii (`rounded-[11px]`, `rounded-[20px]`) outside the `radius.xs` / `radius.sm` / `radius.md` / `radius.lg` scale.
- **Must not** ship interactive components without defined `disabled`, `loading`, and `error` states.

### Migration Note: `/dashboard/sales` → `/dashboard/finance` Surface Mapping
Previous revisions inverted `--surface-muted`, `--surface-raised`, and `--surface-strong`. Current canonical mapping in [frontend/app/globals.css](frontend/app/globals.css) is:
- **Was:** `--surface-muted: lab(7.78...)`, `--surface-raised: lab(90.95...)`, `--surface-strong: oklab(... / 0.045)`
- **Now:** `--surface-raised: lab(7.78201 -0.0000149012 0)`, `--surface-strong: lab(90.952 0 -0.0000119209)`, `--surface-muted: oklab(0.999998 -0.00000980496 0.0000234246 / 0.045)`
- Semantic shadcn roles map cleanly: `--card`/`--popover`/`--sidebar` → `var(--surface-raised)`, `--primary` → `var(--surface-strong)`, `--muted` → `var(--surface-muted)`.

---

## 7. QA Checklist

- [ ] All tokens in `globals.css` match `DESIGN.md` (`surface.*`, `text.*`, `border.*`, `focus.ring`, `space.1..5`, `radius.xs..lg`, `shadow.1..4`, `motion.duration.instant/fast/normal`).
- [ ] Zero raw hex/rgba overrides introduced in shell, card, chart cursor, or terminal components.
- [ ] Every interactive control exhibits all 7 states (default, hover, focus-visible, active, disabled, loading, error).
- [ ] Keyboard shortcuts `Cmd/Ctrl+B` (sidebar) and `Cmd/Ctrl+K` (command terminal) work without pointer input.
- [ ] `CodeBlock` supports keyboard focus scrolling, horizontal overflow containment, empty state, and copy feedback.
- [ ] `DataTable` scrolls internally inside `overflow-x-auto` and displays `EmptyState` for zero matches.
- [ ] Active sidebar navigation exposes `aria-current="page"` and collapses cleanly in `icon` mode with tooltips.
- [ ] Contrast, focus rings, icon-only `aria-label`s, and `prefers-reduced-motion` pass WCAG 2.2 AA verification.
- [ ] Responsive layout passes at `320px`, `768px`, `1024px`, and `1440px` without document horizontal overflow.
- [ ] `bunx tsc --noEmit`, `eslint` on modified files, and `next build` pass with exit code `0`.
