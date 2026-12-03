# Taskman

A minimal web-based task manager for personal daily use. Tasks live in lists, and lists can optionally be grouped. A task has a name, a parent list, an optional due date, and optional extras: a description with checklists, a flag, and recurrence. A daysheet logs progress per day, and Google Calendar sits alongside.

Each authenticated Google user has isolated data under `~/.taskman/users/<email>/`. Live at <https://taskman.website>. Human-facing setup lives in `README.md`; the production deploy guide is `deploy/README.md`.

---

## Agent Workflow

After completing each milestone item:

- Add unit tests for any new API endpoints or service logic
- Run `python -m pytest server/ -v` and confirm all pass
- Run `python -m vulture server --min-confidence 80` and confirm it has no findings
- If the change adds, alters, or removes something a user can see or do, update the Information panel text (`client/src/content/information.md`) in the same commit — see [Keeping the Information panel current](#keeping-the-information-panel-current)
- Check off the item in the milestone's checklist (add a checklist when starting a new milestone)
- Run `git add . && git commit -m "<description>"`

After changes to `server/`, advise the user to restart the web server:

```bash
flask --app server run -p 5050
```

After changes to the frontend source, advise the user to rebuild, then hard-refresh with Cmd+Shift+R:

```bash
cd client && npm run lint
cd client && npm run build
```

Frontend changes must leave both lint and build passing.

Manual checks the user still has to do are tracked in **one** place — [Open manual checks](#open-manual-checks) — not repeated inside each milestone.

### Keeping the Information panel current

`client/src/content/information.md` is the in-app user guide, and it must stay accurate as the app changes. Update it as part of the work, not afterwards:

- **Add / change / remove:** a new feature gets a short entry in the right section, a changed behavior gets its text corrected, and a removed feature gets its text deleted. Check the whole guide for other mentions (a renamed button or icon, a changed default, a limit).
- **What counts:** anything a user can see, click, or rely on — views, controls and their icons, shortcuts like right-click, settings, filters, data-handling or privacy behavior (for example, what is sent to an outside service). Internal refactors, styling tweaks, and bug fixes that restore documented behavior don't need an edit.
- **Style:** concise, direct, and written to the user ("Press the brain icon…"), not about the code. Keep to the existing sections; add a new `#` section only for a genuinely new area (each one becomes a nav pill, so keep titles short).
- **Format limits:** the renderer has no bold or inline code, and a blank line directly under a heading renders as an extra gap, so start the text on the next line. It does support `- ` bullets, `- [ ]` checkboxes, `---` dividers, `#`/`##`/`###` headings, links, and `[label](#anchor)` jumps.
- **Verify:** it is plain text, so rebuild and look at the panel (Settings → Information) after editing, and confirm the claims against the code rather than from memory.

---

## Commands & Stack

| | |
|---|---|
| Backend | Python, Flask (`flask-session`, `cachelib`), Google API clients, `anthropic` |
| Frontend | Vite + React 19 + TypeScript, React Router (`BrowserRouter`) |
| Styling | CSS Modules + global `client/style.css` (tokens, themes, reset, layout, shared utilities) |
| Storage | JSON flat files under `~/.taskman/` (override with `TASKMAN_DIR`) |
| Run API | `flask --app server run -p 5050` (production: `wsgi.py` under gunicorn) |
| Run frontend (dev) | `cd client && npm run dev` — Vite serves the app and proxies `/api` to `127.0.0.1:5050` |
| Tests | `python -m pytest server/ -v` |
| Dead code | `python -m vulture server --min-confidence 80` |
| Frontend checks | `cd client && npm run lint` · `cd client && npm run build` |
| CI | `.github/workflows/ci.yml` (push to `main` + PRs): installs deps, lints and builds the frontend, runs tests and Vulture |

In local development Flask exposes API routes only. In production (`TASKMAN_BASE_URL` set) Flask also serves the built `client/dist` with an SPA fallback.

---

## Project Structure

```
taskman/
  server/                 Flask app and all backend logic
    api.py                App factory, response helpers, and all /api routes
    mcp_routes.py         MCP connector blueprint: /mcp, OAuth 2.1 server, connection management
    __init__.py           Re-exports create_app
    services/             Business logic called by routes
      auth.py             Google OAuth, calendar list/embed URL, next-event fetch
      breakdown.py        AI breakdown (Anthropic API)
      daysheet.py         Log and continue entries
      export.py           Data export payload (JSON)
      mcp_oauth.py        MCP OAuth store: clients, codes, hashed tokens
      mcp_tools.py        MCP tool registry, scope enforcement, JSON-RPC dispatch
      tasks.py            Task CRUD, series, recurrence, flag, description
      utils.py            ServiceError, service() decorator, date helpers, find/require helpers, DB mutations
    db.py                 JSON persistence (per-user db.json)
    config.py             Shared + per-user config loader
    constants.py          Paths, EMPTY_DB, date formats, DaysheetEntryType
    tests/                Pytest suite (test_api, test_auth, test_breakdown, test_daysheet,
                          test_export, test_mcp, test_storage, test_tasks, test_utils; utils.py = shared fixtures)
    pytest.ini            Pytest config
  client/                 Vite + React + TypeScript frontend
    style.css             Global tokens, themes, reset, layout, shared utilities (.action-btn)
    index.html  vite.config.ts  tsconfig.json  eslint.config.js  package.json
    public/               manifest.webmanifest, PWA icons, apple-touch-icon, sounds/
    src/
      main.tsx            Entry: applies the stored theme, then renders <App>
      App.tsx             Root: routing, side-panel history stack, panel wiring
      App.module.css      Layout (content wrapper, main, panel, calendar iframe)
      views/              Route screens: CalendarView, DaysheetView, CardsView, FocusedView, LoginView
      components/
        Panel/            Panel shell + content providers: TaskPanel, SettingsPanel
                          (-> InfoPanel, McpPanel, AppearancePanel), DayCalendarPanel, MarkdownSections
        Sidebar/          Sidebar shell, nav, list/group rows
        tasks/            TaskRow, TaskCard, AddTaskForm, shared task types/styles, DueDate.module.css
        Topbar/           Topbar, NextEventPill, SettingsButton, and the shared controls
                          (ThemeToggle, ColorSwatch)
        icons.tsx         Shared icon components
      hooks/              useAppData, useIsMobile (<=780px), useIsNarrow (<=1024px)
      lib/                api.ts, types.ts, utils.ts, sound.ts, theme.ts, markdown.tsx,
                          panelHistory.ts, breakdownUndo.ts, descriptionDraft.ts
      content/            information.md (Information panel text: the user guide)
  deploy/                 README.md (deploy guide), taskman.service (systemd), taskman.nginx
  wsgi.py                 gunicorn entry point
  requirements.txt  README.md  .env (git-ignored)
```

---

## Backend

### API layer

- `create_app()` in `server/api.py` registers every `/api/*` route and the MCP blueprint. All `/api/*` routes except `/api/oauth/*` and `/api/auth/status` sit behind `require_auth` (session-backed, `flask-session`).
- Task and daysheet routes delegate to service functions in `server/services/`. List/group routes and daysheet-entry edit/delete mutate the DB directly in `api.py`.
- Service functions take typed parameters plus `email` and `tz_name` (per-user scoping and timezone), raise `ServiceError` for validation/domain errors, and are wrapped with `service()` to return `(ok: bool, message: str)`. Functions that return data (e.g. `generate_breakdown`) are not wrapped; they raise `ServiceError` and the route catches it.
- Routes use `respond()` for service results and `ok()` / `fail()` for direct mutations.

### Persistence and config

- `db.py` creates `~/.taskman/users/<email>/db.json` from `EMPTY_DB` when missing and resets to it if the JSON is corrupt. `config.py` keeps shared server config (`secretKey`) in `~/.taskman/config.json` and per-user config in `~/.taskman/users/<email>/config.json`.
- There is **no schema migration layer**. Any new field must be backward-compatible with existing JSON records (normalize missing values when reading, as `GET /api/state` does).

### Time

Completion is stored as `doneAt` UTC timestamps and daysheet entries as UTC `datetime`; due dates are plain `YYYY-MM-DD`. Backend date logic uses the authenticated user's `calendarTimezone`; the frontend syncs the browser timezone into user config on load.

### Auth and sessions

Google OAuth is the only login (no local password). The same flow retrieves the refresh token used for Calendar access. Session cookies are HttpOnly, SameSite=Lax, and Secure in production; production also fails fast if `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` are missing. Reconnecting with a different Google account than the signed-in one is rejected. Every user's DB, config, and calendar list are scoped by email.

### Task behavior

- **Completion:** `done_task` sets `doneAt`, logs a `done` daysheet entry, removes the same-day `continue` entry, and clears `flagged`.
- **Flag:** `flagged` is a plain boolean ("planned for today") that persists across days; flagged tasks sort first within their list. Toggled by right-clicking the row (no button; the context menu is suppressed).
- **Pinned lists:** `pinned` lists appear in every day's daysheet even without entries; `GET /api/daysheet` returns them as `pinnedSections`.
- **Batch add (`add_task_series`):** the trailing number of the typed name is detected and incremented with its zero-padding preserved (`LEC 01` → `LEC 02`…); with no trailing number it appends ` 2`, ` 3`…. `due_i = start_due + i × interval_days` (or, with `weekdays`, the next `count` dates falling on those days, the first being the start itself when it matches; the start defaults to today), max 100 tasks, written in one load/save. Skipping an occurrence is deliberately not a feature — delete the task afterward.
- **Recurring (`recurIntervalDays`):** completing or skipping deletes the occurrence and spawns the next via `_replace_with_next_occurrence` (new id, due date rolled forward from the occurrence's *own* due date, falling back to today; no catch-up). Completing logs to the daysheet; skipping doesn't. A completed occurrence never enters the done list, so re-completing it fails with "not found". The description's checklist is reset for the next occurrence (`reset_checkboxes` unticks `- [x]`/`- [X]`). Recurrence is created from a mode of the batch-add row.
- **Weekday recurring (`recurWeekdays`):** the alternative to `recurIntervalDays` — a sorted, unique list of weekdays, `0` Monday … `6` Sunday, repeating weekly; a task has one or the other (`_recurrence` rejects both). The next occurrence is the first chosen day strictly after the occurrence's own due date (today when it has none), with the same no-catch-up, daysheet, skip, and checklist-reset rules as the interval kind. Adding one with no due date starts it on the next chosen day, today included; a given due date is kept even when it isn't a chosen day. Editing replaces the recurrence as a whole (the field not given is cleared); `edit_task` treats either field in the request as a recurrence update. The batch-add row's ↻ cell toggles weekday mode (calendar icon plus seven day buttons, `WeekdayPicker`): with ∞ it creates one weekday-recurring task, with a count it creates a series on the next matching days. The edit row of a recurring task has a ↻ / calendar toggle (like the add row) that switches it between "every N days" and the weekday picker, and sends the repeat as a whole (`recurIntervalDays` or `recurWeekdays`, the other `null`); leaving the number empty or no day picked stops it repeating. The MCP `add_task`/`edit_task` tools take `recurWeekdays`.

### Google Calendar

- The embed URL (`auth.build_calendar_url`) uses the user's `calendars` config (each `{id, color?}`), else the first 5 of their calendar list with preset colors. The frontend shows week mode, or agenda on mobile, and keeps the iframe in the DOM so switching views is instant. Embed colors: `#E67C73` Flamingo · `#33B679` Sage · `#B39DDB` Wisteria · `#039BE5` Peacock · `#3F51B5` Blueberry · `#7986CB` Lavender · `#8E24AA` Grape · `#F6BF26` Banana · `#F4511E` Tangerine · `#0B8043` Basil · `#D50000` Tomato · `#616161` Graphite.
- **`GET /api/next-event`:** queries every calendar in the effective list (`events().list(singleEvents=True, orderBy="startTime", maxResults=10)`), skips all-day events (the per-calendar lookahead keeps an all-day holiday from hiding a timed event), drops anything more than `MAX_DAYS_AWAY` (6) days out, and returns the earliest timed event as `{title, startIso, endIso, startTime, endTime, date, dayLabel, hasOverlap}`. `startTime`/`endTime` are pre-localized 24-hour `"15.00"` strings (the server owns timezone math); `dayLabel` is `null` today, `"Tmr"` tomorrow, else a 3-letter weekday; `hasOverlap` is true if another candidate starts before this event ends. A dead/revoked token, no refresh token, or no events yields `{"event": null}`, not an error.

### MCP connector

Lets the user's AI agents (e.g. a claude.ai custom connector) read and manage tasks. Mounted in the same Flask app at `/mcp`, calling the service layer directly so validation, timezones, and per-user scoping stay in one place.

- **Transport:** the official `mcp` SDK is ASGI-only, so the small stateless streamable-HTTP JSON-RPC surface (`initialize`, `ping`, `tools/list`, `tools/call`, notifications, batches) is hand-rolled in `mcp_routes.py`; `GET /mcp` returns 405 (no SSE stream).
- **Auth (OAuth 2.1):** discovery (`/.well-known/oauth-protected-resource[/mcp]`, `/.well-known/oauth-authorization-server`), dynamic client registration (`/oauth/register`), `/oauth/authorize` (consent page, CSRF-protected; signed-out users go through the normal Google login and return to the same URL), `/oauth/token` (authorization code with mandatory S256 PKCE, rotating refresh tokens), `/oauth/revoke`. Redirect URIs must be `https`, loopback `http`, or a custom scheme, and must match the registered value exactly; a bad `client_id`/`redirect_uri` renders an error page instead of redirecting. `/mcp` and these endpoints use bearer tokens, not the session cookie, and send permissive CORS headers.
- **Store (`mcp_oauth.py`):** `~/.taskman/mcp_oauth.json` (flock-guarded, mode 0600): clients, single-use 10-minute codes, and token records keyed to the user's email. Codes and tokens are stored only as SHA-256 hashes (access 1h, refresh 30d).
- **Scopes:** the consent screen grants `read`, `read`+`write`, or `read`+`write`+`delete` (`delete` requires `write`; read-only is fully supported). Scopes are enforced on every call: `tools/list` advertises only granted tools, and `tools/call` re-checks, returning an `isError` result without touching data.
- **Tools (`mcp_tools.py`):** read — `list_lists`, `list_tasks`, `get_task`, `get_daysheet`; write — `add_task`, `edit_task`, `complete_task`, `skip_task`, `flag_task`, `set_task_description`, `log_entry`, `continue_task`; delete — `delete_task`, `delete_list`, `delete_group`, `delete_daysheet_entry`.
- **Management:** session-authenticated `GET /api/mcp/connections` and `POST /api/mcp/revoke` back the Connected Agents view.

### AI breakdown

`POST /api/task-breakdown` (`{taskId}`) turns a task's description into a checklist of subtasks with the Anthropic API (`ANTHROPIC_API_KEY`, model `claude-haiku-5-5`). It is stateless and read-only: it returns the proposed text, and the frontend saves it through the normal `task-description` route.

- **Behavior:** the description is the user's own writing — messy notes to organize, a request to fulfil ("list common fortnightly tasks"), or both. Notes become `- [ ]` lines (nested sub-steps), keep non-actionable context as plain text, keep ticked items ticked, and add nothing the notes don't imply. Requests and vague goals are fulfilled with up to about 10 concrete subtasks, replacing the request line. Pure reference text comes back unchanged. The task name, list, group, and due date go in a `<context>` block, the description in `<notes>`; echoed context lines and code fences are stripped. Treating requests in the description as instructions is safe because the output only lands in that same description.
- **Limits:** 20k characters in and out; 10 calls per user per 10 minutes (in-memory, per gunicorn worker). `NotConfigured` maps to 503 and `RateLimited` to 429.
- `GET /api/config` returns `aiEnabled` (key present); without a key the button stays but is disabled (tooltip says it isn't set up), so every task panel header looks the same. Task text is sent to Anthropic only when the button is clicked.

---

## Frontend

### Organization and routing

Route screens live in `views/`, reusable UI in `components/`, shared hooks in `hooks/`, and generic helpers/types in `lib/`. `useAppData` loads config and state, exposes `act(path, body)` (post, play the done/continue sound, refresh), and refetches on tab focus. The sidebar lists Calendar, Daysheet, and Tasks, then groups and lists alphabetically with "Others" last; on mobile (≤780px) it becomes a full-page overlay behind a burger icon.

### Styling and tokens

CSS Modules for component-local styling; global tokens, themes, layout, and shared utilities in `client/style.css`. Repeated visual constants are custom properties rather than hardcoded:

- **Theme:** `--bg --primary --primary-bg --border --divider --text-1/2/3 --accent --accent-bg --shadow-color`; light and dark blocks (`data-theme` on `<html>`). `--divider` equals `--border` in light themes and is lighter in dark so hairlines stay visible on the textured panels.
- **Colors:** `--red/-bg`, `--pink/-bg`, `--green`, `--yellow`; due-date colors `--due-past/-bg` and `--due-today/-bg` (default red/pink, user-overridable; future uses `--accent`).
- **Sizes:** `--btn-w` 15, `--timeline-action-w` 20, `--panel-btn-w` 20 (panel header buttons and the focused view's pin), `--logo-w` 25, `--control-w` 35 (settings list controls), `--theme-w` 45 (round settings buttons), `--icon-w`/`--icon-w-btn` 16, `--checkbox-w` 13, `--desc-line-height` 1.6, spacing `--sp-lg/md/sp/sm/xs/2xs`, radii `--r-lg/--r/--r-sm/--r-full`.
- **Motion:** `--animation-d-sm/md/lg`, `--icon-scale-hover` (the hover growth, currently `1` = off).
- **Button hover (one style, documented in `style.css`):** text darkens, the background takes a `--primary-bg` tile, a border (if the control has one) darkens to `--text-3`, and icon-only buttons may grow by `--icon-scale-hover` (currently `1`, so no growth) (the hover growth, currently `1` = off). Accent color marks a switched-on or selected control, not hover, and a control that already has a colored background gets no tile on hover (only the darker border). Exceptions: a task row's action icons take the row's due color (`--due-color`) on a light tint of it (`--due-bg`) — the neutral tile when an active task has no due date, the accent on done rows — and the filter pills only darken their text and grow half as much (a tile would hide their sliding indicator). The task rows, the next-event pill and the gear (`outlineHover`) are exceptions too: only their border darkens, no background tint. Inside a tinted hover row (sidebar rows) a button's tile is the deeper `--tile-deep` so it stays visible. A tile on a button that must not change size uses a spread `box-shadow` (or padding offset by a negative margin on the icon) instead of padding. New buttons should use this style.

`.action-btn` is a plain global class (used by name across components, not via a CSS Module).

CSS gotchas learned the hard way:

- The global reset sets `box-sizing: border-box`; opt into `content-box` when padding should add to a `min-height`.
- A module rule can lose to a global one of equal specificity depending on stylesheet order (e.g. `.action-btn` sizing); use a more specific selector like `.row > .revoke`.
- Positioned elements paint above non-positioned siblings. Hairlines drawn as the *next* sibling's `box-shadow` (the settings list rows, the add-task toggles) need every sibling positioned, or the earlier one covers the line.
- The global `:where(input, textarea, …):focus-visible` accent ring ties on specificity with a plain class's `outline: none` (the `:focus-visible` adds a pseudo-class) and can win; to remove it from a control, set `outline: none` on `.x:focus-visible`. Check the computed `outline`, not just `border-color`, when testing focus styling.
- Form controls don't inherit the font; set `font: inherit` before any `em` math on an input.
- An SVG inside a narrow flex button is a shrinkable flex item; add `flex-shrink: 0` if it must keep its size.
- Icons drawn on a 24-unit grid render thinner than 16-unit-grid ones at the same size (a 1.8 stroke scales to 1.2px at 16px); use a stroke of about 2.7 (1.8 × 24/16) on a 24-grid icon to match, and scale it down if you enlarge the icon.
- `overflow: hidden` (for an ellipsis) plus `line-height: 1` clips descenders like the "g"; use about `1.3` on truncating labels.

### Markdown renderer

`lib/markdown.tsx` is a small hand-rolled subset parser (`renderMarkdown`, `checkboxProgress`, `extractHeadings`, `CHECKBOX_LINE`) rather than a library: the content is always author-controlled and only needs a few constructs, so a CommonMark/remark pipeline would add dependency and bundle weight for no benefit. It supports `- [ ]` / `- [x]` checkboxes (live inputs in read-only views), `-` / `*` bullets, `---` / `***` / `___` separators, pipe tables (a `| a | b |` header, a `|---|:-:|` divider row with optional alignment colons, then rows; styled via `tableClassName`), `#`/`##`/`###` headers (slugified `id`s), raw URLs, and `[label](target)` links (`#anchor` scrolls inside the panel; external links open in a new tab). Math and symbols are typed as Unicode directly; there is no LaTeX renderer. `MarkdownSections` adds a sticky pill nav generated from the top-level `#` headers so nav and content can't drift apart.

### Task rows and cards

`TaskRow` shows the name, a due label, a description icon, a right-edge progress bar for checklist completion, and a flag border. The due label, flag border, progress bar, and the row's action-icon hovers all use the task's due-state color (past, today, or future/accent), set per row as `--due-color` / `--due-bg`; completed rows stay on the accent. The row also hosts the recurring marker, a skip button (recurring, non-done rows only, behind `confirm()`), and the edit/move/duplicate/delete actions. `AddTaskForm` has single and batch modes (the batch row's ↻ and × cells are the same width as the stack toggle above, without its divider, with each input flush against its cell, so the days-between input starts exactly under the stack toggle's divider, and the times input grows to the row's right edge); recurring mode lives in the batch row as a toggle on the × cell (pressed, it becomes the ∞ icon in the accent color), where the count field stays as a visible box but becomes uneditable with a muted em dash (`—`) placeholder, since a recurring task has no count (it must remain `type="number"`: a `type="text"` input in the add row matches the borderless `.inlineAdd input[type=text]` rule and loses its box; the typed count is kept for when it's switched back).

### Side panel

One persistent `<Panel>` shell (`components/Panel/Panel.tsx`) is rendered by `App.tsx` and fed whichever header/body pair is active, so switching content never remounts it and the entrance animation only plays on a genuine closed→open transition. Closing is two-phase: `panelMounted`/`panelClosing` (timed to `PANEL_EXIT_MS` = `--animation-d-lg`) keep the last content on screen for the slide-out. The shell provides: slide in/out, drag-to-resize from its left edge (360px minimum, snaps to full width past ~85%, width persisted in `localStorage` and discarded in the narrow layout), a full takeover at ≤1024px, Escape-to-close, and a fixed header over an independently scrolling body.

**Content** (a `PanelEntry`): a task (`TaskPanel`), settings (`SettingsPanel`), or the day schedule (`DayCalendarPanel`: the calendar embed in `mode=AGENDA` with `dates=<date>/<date+1>`, because Google's embed has no single-day grid and a zero-length range renders blank).

**History and Back:** `App.tsx` keeps `panelStack: PanelEntry[]`; the top is what's showing. `lib/panelHistory.ts` has the pure helpers: `pushEntry` (re-opening the top entry is a no-op; capped at 20), `goBack` (pops, skipping entries whose task no longer exists), `canGoBack`. Each settings view switch is its own step (deselecting a view too). The gear closes settings when already showing; the ✕, Escape, a route change (narrow layout only; on desktop the panel stays open across pages, a full-width one dropping back to the default width), or the shown task vanishing clears the whole stack. Escape always closes the whole panel; Back is an explicit button, shown (via the shell's `onBack` prop) only when there is a valid entry to return to.

**Header layout:** every panel's header has the same buttons: a leading back/forward group (always shown, dimmed when unavailable) and a top-anchored actions container with the AI breakdown button and the ✕ (the brain is `TaskPanelActionsIdle`, dimmed and inert, on settings and the schedule). Buttons are `--panel-btn-w` boxes (arrow/brain icons 16px, a `--fs` ✕), centered on the header's first line (`--header-first-line`, the same for every panel). Centered headers (task, settings, schedule) balance the two sides with padding computed from `--trailing-w` (always two buttons wide, set on the shell's `.header`) and `--leading-w`, so the centerline is the panel's.

- **Task header:** a three-column grid with the title on the panel's exact centerline, the list name right-aligned on its left and the due date on its right, both sharing one `.meta` style (the due date's color comes from its due class). The side columns are equal-width (`minmax(0,1fr) auto minmax(0,1fr)`), so the line fits only if the title plus twice the wider side (and the gaps) fits the header's content width. `TaskPanelHeader` checks that in a layout effect from the texts' *natural* widths (the title's inner span, `scrollWidth` of the two metas, so the answer doesn't depend on the layout currently shown) and otherwise adds `.headerStacked`: the title alone on the first line (still ellipsized if wider than the panel) and the list name and due date together, centered, underneath. The AI breakdown button (`TaskPanelActions`) goes in the actions container.
- **Task body:** editable description with a 600ms debounced save (`descriptionDraft` marks an unsaved edit so the AI button waits), rendered via the markdown parser outside edit mode. It adopts server-side changes (AI result, revert) unless the user is editing or has an unsaved edit.
- **AI breakdown button:** brain icon; a spinner while running, a shake for "nothing to organize", a shake plus red flash for an error. After a run, an undo entry `{before, after}` is stored in `localStorage` per task (`lib/breakdownUndo.ts`) and the button becomes **Revert** while the description still equals `after` exactly — any edit, ticking a box included, swaps back to the brain, and undoing the edit brings Revert back. Single-level; per-browser by design (the AI result itself is saved on the server, so only the ability to restore the old text is at risk). Disabled while the description is empty or unsaved, and when the server has no AI key (it is never hidden).

### Settings

The gear (topbar; an 18px `SettingsIcon` SVG, a little larger than the 16px icons) toggles the settings panel. Settings is a list page, the same on every screen size: the header is a centered title ("Settings", or the open page's name) and the body (`SettingsMenu`) is three bordered groups of labelled rows with hairlines between them — views (Information, Connected Agents, Appearance, each with a chevron), quick actions (Sound with its On/Off state, Download your data, which just points the browser at `GET /api/export`, a JSON attachment), and Sign out (with a confirm) — so a view is never mistaken for an action and icons never need hover labels. Choosing a view opens it as its own page in the panel and is a history step, so the panel's Back button returns to the list; opening settings from the gear starts on the list.

Tradeoff: settings and tasks share the one side panel, so opening settings replaces an open task (and vice versa).

- **Information:** the user guide from `content/information.md`, read-only. Each `#` heading becomes a nav pill. Update it with every user-visible change (see [Keeping the Information panel current](#keeping-the-information-panel-current)).
- **Connected Agents (`McpPanel`):** one row per connected MCP client — a ✕ revoke button (confirm), the name, and an `R | W | X` capsule on a light `--primary` background showing the granted scopes cumulatively (accent when granted, `--text-2` otherwise; full label in the tooltip).
- **Appearance (`AppearancePanel`):** a row with the `ThemeToggle` labelled for what it switches to ("Dark Mode", or "Light Mode" while dark is active), then "Future Tasks" (the accent), "Today's Tasks", and "Past Tasks", each name in its color beside a `ColorSwatch` (a small squarish color tile, `--r-sm` corners; the row's controls have no box of their own, only the shared hover tile). Click opens the native color picker (seeded from the color in effect, via `cssColorToHex`, since defaults are `oklch()`); right-click resets to the default.
- **List pages:** the settings list, Connected Agents and Appearance share `listContent` / `listGroup` / `listRow` in `Panel.module.css`: light `--primary` bordered groups straight on the panel (no textured `contentBox` here; the description and Information panels keep it), the whole list capped at `--list-max-w` (420px) and centered so rows don't stretch across a wide or full-width panel, rows `--theme-w` tall with a hairline between them (the next row's top `box-shadow`, every row positioned). The settings menu rows are buttons with the shared hover tile; the Connected Agents and Appearance rows hold their own controls.

### Theme and colors

The light/dark theme follows the browser's color scheme until the user toggles it; only a toggle is stored (`localStorage`), so "nothing recorded" keeps meaning "use the browser default" and the app tracks live OS changes while nothing is stored. `lib/theme.ts` holds it as a tiny external store (`useTheme`, `setTheme` for user choices, `applyTheme` which doesn't persist), and `initTheme()` in `main.tsx` applies it before the first render. The accent (future), past, and today colors are stored per-user on the server (`accentColor`, `pastColor`, `todayColor`; `null` = default) so they follow the user across devices, and are applied by `App.tsx` via `lib/theme.ts` (`applyAccent`, `applyDueColors`) as inline overrides on `<html>`, with `-bg` tints made by appending the `1a` alpha suffix. Colors apply to both themes. They live in the app shell, not in the settings controls, because those controls only mount while the panel is open.

### Next-event pill

`NextEventPill` (topbar) fetches independently of `useAppData`: it polls every 60s, refetches on tab focus, and sets a one-off timer at the event's `endIso` so it advances the moment the event ends. A 30s tick re-derives its display with no refetch: the `start – end` interval (with the day label, e.g. `Tmr`, prefixed) by default, `N min` once under an hour away, and `Now` in the due-today color while the event is in progress. An overlap shows a second, offset calendar icon behind the first. Clicking opens the day schedule in the side panel.

---

## Reference

### Frontend routes

| Path | View |
|---|---|
| `/` | Redirects to `/tasks` |
| `/tasks` | Cards view (all lists, or one group via `?group=<id>`) with All / Week / Day filter pills |
| `/list/:listId` | Focused view of one list (pending + completed; the count and a pin toggle sit in the header) |
| `/daysheet` | Day sheet with date navigation |
| `/calendar` | Embedded Google Calendar |
| `/login` | "Sign in with Google" (public) |

### API endpoints

All routes require a session except where noted. Mutations are `POST` with a JSON body and return `{ok, message}`.

| Area | Endpoints |
|---|---|
| Auth (public) | `GET /api/auth/status`, `GET /api/oauth/start`, `GET /api/oauth/callback`; `POST /api/logout` |
| Config | `GET /api/config` (calendar URL, timezone, calendars, `accentColor`, `pastColor`, `todayColor`, `calendarAuthValid`, `aiEnabled`); `POST /api/config/timezone`, `/api/config/accent-color`, `/api/config/due-color` (`{which: "past"\|"today", color}`) |
| State | `GET /api/state` (groups, lists, tasks normalized for legacy records, `today`); `GET /api/daysheet?date=` (entries + `pinnedSections`); `GET /api/next-event`; `GET /api/export` (everything the user owns as a downloadable JSON file: `{app, version, exportedAt, groups, lists, tasks, daysheet}`, tasks normalized; never credentials, tokens or settings) |
| Tasks | `/api/add`, `/api/add-series`, `/api/edit`, `/api/delete`, `/api/duplicate`, `/api/move-task`, `/api/done`, `/api/undo`, `/api/skip-task`, `/api/flag-task`, `/api/task-description`, `/api/task-breakdown` |
| Lists / groups | `/api/add-list`, `/api/rename-list`, `/api/delete-list`, `/api/move-list`, `/api/pin-list`; `/api/add-group`, `/api/rename-group`, `/api/delete-group` |
| Daysheet | `/api/log`, `/api/continue`, `/api/daysheet/edit`, `/api/daysheet/delete` |
| MCP management | `GET /api/mcp/connections`, `POST /api/mcp/revoke` |
| MCP / OAuth (bearer token, public discovery) | `/mcp`, `/.well-known/oauth-*`, `/oauth/register`, `/oauth/authorize`, `/oauth/token`, `/oauth/revoke` |

### Database schema (`db.json`)

```json
{
  "groups":   [{ "id": "uuid", "name": "UNSW" }],
  "lists":    [{ "id": "uuid", "name": "COMP3131", "groupId": "uuid | null", "pinned": false }],
  "tasks":    [{ "id": "uuid", "name": "Finish Assignment 5", "listId": "uuid", "due": "2026-04-30 | null",
                "doneAt": "2026-04-26T04:32:05Z | null", "description": "", "flagged": false,
                "recurIntervalDays": "7 | null", "recurWeekdays": "[0, 2, 4] | null" }],
  "daysheet": [{ "id": "uuid", "datetime": "2026-04-26T04:32:05Z", "listId": "uuid",
                "type": "log | continue | done", "text": "Talked with Baba" }]
}
```

### Config

Shared (`~/.taskman/config.json`): `secretKey` (generated on first run). Per-user (`~/.taskman/users/<email>/config.json`):

```json
{
  "calendars": [{ "id": "you@gmail.com", "color": "#B39DDB" }],
  "calendarTimezone": "America/Sydney",
  "googleRefreshToken": "…", "googleEmail": "you@gmail.com",
  "accentColor": "#rrggbb | null", "pastColor": "#rrggbb | null", "todayColor": "#rrggbb | null"
}
```

`calendars` is optional (falls back to the user's first 5 calendars). MCP OAuth state is separate, in `~/.taskman/mcp_oauth.json`.

### Environment variables

Loaded from `.env` in the project root (`python-dotenv`).

| Variable | Purpose |
|---|---|
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google OAuth credentials (required in production) |
| `TASKMAN_BASE_URL` | Production base URL (`https://taskman.website`). Its presence switches on production mode (secure cookies, `client/dist` serving) and drives OAuth redirect and MCP issuer URLs |
| `ANTHROPIC_API_KEY` | Optional; enables AI breakdown |
| `TASKMAN_DIR` | Optional; overrides `~/.taskman` |

Google OAuth setup: a Google Cloud project with the Calendar API enabled and an OAuth 2.0 credential. Authorised redirect URIs: `http://127.0.0.1:5050/api/oauth/callback` (dev) and `https://taskman.website/api/oauth/callback` (production).

---

## Deployment

Production runs on a DigitalOcean Ubuntu VPS: nginx (HTTPS via Let's Encrypt) proxies everything to gunicorn (2 workers, `127.0.0.1:8000`) under systemd, and Flask serves the built frontend with an SPA fallback on a single domain, `https://taskman.website`. Per-user data lives under `~/.taskman/` on the server. The frontend uses same-origin `/api`, is installable as a PWA (`manifest.webmanifest` + icons, usable from an iPhone home screen), and nginx needs no per-route config for `/mcp`, `/oauth/*`, or `/.well-known/*`. Full steps (and updating) are in `deploy/README.md`.

---

## Milestones

Detailed behavior is documented in the sections above; this is the history. ✅ = complete.

1. **Server** ✅ — Flask REST API, service layer, JSON persistence, config loader.
2. **Client** ✅ — cards, focused, and daysheet views; filter pills; sidebar; task/list/group/daysheet operations; continue; light/dark; React Router; CSS Modules.
3. **Google Calendar** ✅ — multi-calendar embed with per-calendar colors; agenda view on mobile.
4. **Task descriptions** ✅ — `description` field, side panel with debounced save, linkified URLs, resizable panel.
5. **Google OAuth** ✅ — sole login method; refresh token reused for Calendar.
6. **Multi-user** ✅ — DB, config, and calendars scoped by email.
7. **Deploy** ✅ — VPS, gunicorn/systemd/nginx, secure cookies, PWA, CI. *Manual smoke test still open.*
8. **Pin lists** ✅ — pinned lists always show in the daysheet.
9. **Flag tasks** ✅ — right-click "planned for today" marker.
10. **Batch task addition** ✅ — numbered series with weekly-style due dates.
11. **Recurring tasks** ✅ — complete/skip rolls to the next occurrence.
12. **Description checklists** ✅ — `- [ ]` lines, progress bar, per-occurrence reset.
13. **Accent color picker** ✅ — per-user accent stored on the server.
14. **Information panel** ✅ — user guide with section nav.
15. **Next-event pill** ✅ — topbar pill with countdown, overlap indicator, click-to-open day schedule.
16. **MCP server** ✅ — OAuth 2.1 connector with read/write/delete scopes and connection management. *Manual connector test open.*
17. **AI breakdown** ✅ — description → checklist with local undo.
18. **Settings panel** ✅ — replaced the dropdown with a side panel (an icon capsule at first; now a labelled list page). *Manual check open.*
19. **Panel back button** ✅ — panel history stack and a Back button. *Manual check open.*
20. **Configurable due colors & Appearance view** ✅ — past/today/future colors, dark mode moved into Appearance. *Manual check open.*
21. **Weekday recurring tasks** ✅ — repeat weekly on chosen days; weekday picker in the add and edit rows, weekday batches, MCP support. *Manual check open: in the batch row press ↻ for the calendar icon and the day buttons; with ∞ add a task on e.g. Mon/Wed/Fri and complete or skip it to confirm it rolls to the next chosen day; with a count add a series and check the dates; edit a weekday task's days from its edit row; the row's repeat icon tooltip lists the days.*
22. **Data export** ✅ — a Settings button that downloads all lists, tasks and the daysheet as JSON (`GET /api/export`); no import yet (the `version` field leaves room for it). *Manual check open: press the download icon in Settings and confirm a `taskman-<date>.json` file saves with your data and no sign-in details.*

---

### Future

- Daysheet analytics - skip days with no daysheet entry - maybe AI comments like Strava?
- Native calendar (or at least a visual wrapper)
- Screen mates - overlay at the bottom right corner - get fed and grow/transform as we complete tasks - need animations - avatar store in the future?
- Mobile improvements, seperate app, offline use, apple liquid glass integration
- Get users
