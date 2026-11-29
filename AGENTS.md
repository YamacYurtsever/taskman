# Taskman

A minimal web-based task manager built for personal daily use. Tasks are organized into lists, and lists can be optionally grouped. Each task has a name, a parent list, and an optional due date. Each authenticated user has their own JSON data file at `~/.taskman/users/<email>/db.json`.

---

### Agent Workflow

After completing each milestone item:

- Add unit tests for any new API endpoints or service logic
- Run `python -m pytest server/ -v` and confirm all pass
- Run `python -m vulture server --min-confidence 80` and confirm it has no findings
- Check off the item in the milestones section
- Run `git add . && git commit -m "<description>"`

After changes to `server/`, advise the user to restart the web server:

```bash
flask --app server run -p 5050
```

After changes to the frontend source, advise the user to rebuild:

```bash
cd client && npm run lint
cd client && npm run build
```

Then hard-refresh with Cmd+Shift+R.

Frontend changes should leave both lint and build passing.

---

### Project Structure

```
taskman/
  server/               Flask app and all backend logic
    api.py              App factory, response helpers, and all routes
    mcp_routes.py       MCP connector blueprint: /mcp, OAuth 2.1 server, connection management
    __init__.py         Re-exports create_app from api.py
    services/           Business logic called by routes
      breakdown.py      AI breakdown: description to checklist via the Anthropic API
      daysheet.py       Log and continue entry operations
      mcp_oauth.py      MCP OAuth store (clients, codes, hashed tokens)
      mcp_tools.py      MCP tool registry, scope enforcement, JSON-RPC dispatch
      tasks.py          Task CRUD operations
      utils.py          Service decorator, errors, date helpers, find/require helpers, DB mutations
    db.py               JSON persistence (~/.taskman/users/<email>/db.json)
    config.py           Shared + per-user config loader (~/.taskman/config.json, ~/.taskman/users/<email>/config.json)
    constants.py        Shared constants and DaysheetEntryType
    tests/              Pytest test suite
      test_api.py       Flask route tests
      test_auth.py      Auth, login, OAuth, and config route tests
      test_breakdown.py AI breakdown service and route tests (API client mocked)
      test_daysheet.py  Daysheet service tests
      test_mcp.py       MCP OAuth flow, scope enforcement, and tool tests
      test_tasks.py     Task service tests
      test_utils.py     Utility function tests
      utils.py          Shared test fixtures and DB patching helpers
    pytest.ini          Pytest config (pythonpath, testpaths)
  client/               Vite + React + TypeScript frontend
    style.css           Global tokens, themes, reset, layout, shared utilities
    src/
      App.tsx           Root component and route composition
      App.module.css    Layout styles (content wrapper, main, detail panel, calendar iframe)
      main.tsx          React entry point, imports global styles
      views/            Route-level screens: CalendarView, DaysheetView, CardsView, FocusedView, LoginView
      components/       Reusable UI
        Panel/          Panel.tsx shell + its content providers: TaskPanel (task header/description), SettingsPanel (icon row + InfoPanel / McpPanel views), DayCalendarPanel
        Sidebar/        Sidebar shell, nav, list/group rows, shared sidebar types
        tasks/          TaskRow, TaskCard, AddTaskForm, shared task types/styles
        Topbar/         Topbar shell (filter pills), gear button, and the settings icon buttons (info, agents, theme, sound, accent)
        icons.tsx       Shared icon components
      hooks/            App-level React hooks (useAppData, useIsMobile, useIsNarrow)
      lib/              api.ts, types.ts, utils.ts, sound.ts, markdown.tsx (hand-rolled description parser)
    index.html
    vite.config.ts
    tsconfig.json
    package.json
```

---

### Implementation Notes

- The Flask server exposes a REST API from `create_app()` in `server/api.py`.
- Task and daysheet routes delegate to service functions in `server/services/`; list/group and daysheet-entry edit/delete routes currently mutate the DB directly in `server/api.py`.
- Service functions use typed parameters, raise `ServiceError` for validation/domain errors, and are wrapped with `service()` from `server/services/utils.py` to return `(ok: bool, message: str)`.
- API routes use `respond()` for service results and `ok()` / `fail()` for direct route mutations.
- There is no schema migration layer. Any new task fields must be backward-compatible with existing JSON records.
- `server/db.py` creates `~/.taskman/users/<email>/db.json` from `EMPTY_DB` if missing and resets to `EMPTY_DB` if the JSON is corrupt.
- `server/config.py` stores shared server config in `~/.taskman/config.json` and per-user config in `~/.taskman/users/<email>/config.json`.
- Task completion is stored as `doneAt` UTC timestamps, and daysheet entries store UTC timestamps in `datetime`.
- Backend date logic uses the authenticated user's `calendarTimezone`; the frontend syncs the browser timezone into user config.
- In local development the Flask server exposes API routes only; Vite serves the frontend separately and proxies `/api` to Flask on port 5050. In production, Flask also serves the built `client/dist` bundle with an SPA fallback (see Milestone 7).
- Routing uses React Router (`BrowserRouter`).
- Frontend organization is route-oriented: route screens live in `client/src/views/`, reusable UI lives in `client/src/components/`, shared hooks live in `client/src/hooks/`, and generic helpers/types live in `client/src/lib/`.
- Styles use CSS Modules for feature/component-local styling. Global tokens, layout, and shared utilities (including `.action-btn`, used as a plain global class name across components rather than a CSS Module import) live in `client/style.css`.
- Repeated visual constants (animation durations, icon sizes, shadow color, hover-scale factor) are CSS custom properties in `client/style.css` rather than hardcoded per-component — e.g. `--animation-d-sm/md/lg`, `--shadow-color` (theme-aware, white shadows in dark mode), `--icon-scale-hover`.
- Description-style text (task descriptions, and later the info panel) is parsed by a small hand-rolled subset parser in `client/src/lib/markdown.tsx` (`renderMarkdown`, `checkboxProgress`, `CHECKBOX_LINE`), not a markdown library — the content is always author-controlled and only needs a few constructs (checkboxes, `-` / `*` bullets, `---` / `***` / `___` separators, raw-URL links, plus the headers and `[label](target)` links from Milestone 14), so a general CommonMark/remark pipeline would add significant dependency and bundle weight for no real benefit here.
- `components/Panel/` holds the generic resizable/closable side-panel shell (`Panel.tsx`: slide-in/slide-out animation, drag-to-resize with full-width snap, mobile/narrow full-takeover, Escape-to-close, fixed header + independently-scrolling content body) alongside its two content providers, `TaskPanel.tsx` (`TaskPanelHeader`/`TaskPanelBody`, task name/list/due + description) — the header is a three-column grid with the title on the panel's exact centerline and the list name (right-aligned) and due date (left-aligned) vertically centered on either side, sharing one `.meta` style so they differ only in color (the due date's comes from its due-state class); the side columns are equal width and shrink with ellipsis before the title does, and left padding balances the right-hand actions container so the centerline is the panel's. The AI breakdown button (`TaskPanelActions`) is passed to the shell as `headerActions` and rendered in the same container as the close button so the two stay aligned and `InfoPanel.tsx` (`InfoPanelHeader`/`InfoPanelBody`, the static reference content). Neither content provider renders `<Panel>` itself — `App.tsx` renders a single, persistent `<Panel>` (not one per content type) and feeds it whichever pair of `header`/`children` is active, so switching between task and info content never remounts the panel shell and the entrance animation only plays on a genuine closed→open transition, never on a content swap while already open. Closing is a two-phase unmount: `App.tsx` tracks `panelMounted`/`panelClosing` (timed to `PANEL_EXIT_MS`, matching `--animation-d-lg`) so the panel keeps rendering its last content and playing the `panelSlideOut` animation for the exit duration before actually being removed, instead of vanishing instantly.

---

### Routes

| Path | View |
|---|---|
| `/` | Redirects to `/tasks` |
| `/tasks` | Cards view (all lists / filtered to a group via `?group=<id>`) |
| `/list/:listId` | Focused view for a single list |
| `/daysheet` | Day sheet with date navigation |
| `/calendar` | Embedded Google Calendar |
| `/login` | "Sign in with Google" (public) |

---

### Database Schema

```json
{
  "groups":   [{ "id": "uuid", "name": "UNSW" }],
  "lists":    [{ "id": "uuid", "name": "COMP3131", "groupId": "uuid | null", "pinned": false }],
  "tasks":    [{ "id": "uuid", "name": "Finish Assignment 5", "listId": "uuid", "due": "2026-04-30 | null", "doneAt": "2026-04-26T04:32:05Z | null", "description": "", "flagged": false, "recurIntervalDays": "7 | null" }],
  "daysheet": [{ "id": "uuid", "datetime": "2026-04-26T04:32:05Z", "listId": "uuid", "type": "log | continue | done", "text": "Talked with Baba" }]
}
```

---

### Tech Stack

- **Backend:** Python, Flask
- **Frontend:** Vite + React + TypeScript, React Router
- **Styling:** CSS Modules + global `client/style.css` (tokens, layout, shared `.action-btn` utility)
- **Storage:** JSON flat files (`~/.taskman/users/<email>/db.json`, `~/.taskman/users/<email>/config.json`)
- **Tests:** `python -m pytest server/ -v`
- **Frontend lint:** `cd client && npm run lint`
- **Frontend build:** `cd client && npm run build`
- **Dead code check:** `python -m vulture server --min-confidence 80`
- **CI:** `.github/workflows/ci.yml` — installs deps, builds frontend, runs tests and Vulture

---

### Milestones

##### Milestone 1 — Server

- [x] Flask server with REST API in `server/api.py`
- [x] Service layer in `server/services/`
- [x] JSON persistence in `server/db.py`
- [x] Config loader in `server/config.py`

##### Milestone 2 — Client

- [x] Cards view: all lists/groups with pending tasks, 4-column responsive grid
- [x] Focused view: single list with pending + completed tasks
- [x] Daysheet view: day sheet with date navigation
- [x] Focused view and daysheet fill full width on mobile
- [x] Filter pills: All / Week / Day
- [x] Sidebar: Calendar + Daysheet + Tasks nav, groups, lists, alphabetical with Others last
- [x] Sidebar collapses to a full-page overlay from a burger icon on mobile
- [x] Add / duplicate / mark done / undo / delete / rename / move tasks
- [x] Create / rename / delete lists and groups
- [x] Move list to group / ungroup
- [x] Add / edit / delete daysheet log entries
- [x] Continue task (logs to daysheet)
- [x] Light/dark mode toggle (persisted to `localStorage`)
- [x] React Router — URL-based navigation, browser back/forward support
- [x] CSS Modules — styles co-located with each component

##### Milestone 3 — Google Calendar

- [x] Google Calendar iframe embedded (week view by default)
- [x] Multi-calendar support via `~/.taskman/config.json`
- [x] Per-calendar color override via embed `color` param
- [x] Calendar iframe scales to viewport width and switches to agenda view on mobile
- [x] iframe kept in DOM — switching views shows/hides it instantly

###### Calendar Config (`~/.taskman/config.json`)

```json
{
  "calendars": [
    { "id": "you@gmail.com", "color": "#B39DDB" },
    { "id": "other@group.calendar.google.com", "color": "#E67C73" }
  ],
  "calendarTimezone": "America/Sydney"
}
```

Google Calendar embed colors: `#E67C73` Flamingo · `#33B679` Sage · `#B39DDB` Wisteria · `#039BE5` Peacock · `#3F51B5` Blueberry · `#7986CB` Lavender · `#8E24AA` Grape · `#F6BF26` Banana · `#F4511E` Tangerine · `#0B8043` Basil · `#D50000` Tomato · `#616161` Graphite

##### Milestone 4 — Task Descriptions

- [x] Add `description` field to task schema (backward-compatible - fill previous ones)
- [x] API endpoint to read/write a task description
- [x] Small icon on task rows when a description exists
- [x] Task detail panel: name, list, due date at top; editable textarea below; debounced save; Escape closes
- [x] Opens as side panel when wide enough, replaces main content on mobile
- [x] Raw URLs in descriptions rendered as clickable links
- [x] Panel is manually resizable by dragging its left border above the narrow breakpoint: clamped to a `360px` minimum, snaps to full-width past ~85% of the available space (matching the narrow-breakpoint cover behavior), manual width persisted in `localStorage` and discarded once the viewport crosses into the narrow breakpoint

##### Milestone 5 — Authentication & Google OAuth ✅

Google OAuth is the sole login method — no local password. The OAuth flow both authenticates the user and retrieves the refresh token used for calendar auto-fetch. `require_auth` gates all `/api/*` routes except `oauth/*` and `auth/status`; session-backed auth via `flask-session`.

###### Google OAuth setup note

Requires a Google Cloud project with the Calendar API enabled and an OAuth 2.0 credential. Set the authorised redirect URI to `http://127.0.0.1:5050/api/oauth/callback`. Export `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` before starting the server.

##### Milestone 6 — Ownership & Multi-user ✅

Each authenticated Google user sees only their own data: DB, config, and calendar list are all scoped by the authenticated user's email (see Database Schema note above and `server/db.py` / `server/config.py`).

##### Milestone 7 — Deploy

Target a small Ubuntu VPS on DigitalOcean as the first production deployment. Serve the built frontend and Flask API on a single HTTPS domain behind `nginx`, run Flask with `gunicorn` under `systemd`, and keep per-user data on the VPS filesystem under `~/.taskman/`. The goal is to use Taskman across devices, including opening it in Safari on iPhone and saving it to the home screen. The main goals are: no hardcoded localhost URLs, secure session cookies in production, reliable same-origin auth across devices, and a documented repeatable deploy flow.

Production deployment:

- Live URL: `https://taskman.website`
- VPS stack: DigitalOcean Ubuntu, Gunicorn, nginx, systemd, Let’s Encrypt
- Production deploy guide: `deploy/README.md`
- Production OAuth callback: `https://taskman.website/api/oauth/callback`

All items complete: environment-driven URLs, production `client/dist` serving with SPA fallback, hardened session cookies in production, fail-fast on missing env vars, same-origin `/api` in the built frontend, PWA installability (`manifest.webmanifest` + icons), gunicorn/systemd/nginx deploy assets (see `deploy/README.md`), and CI coverage for all of the above.

- [ ] Manual production smoke test on desktop and iPhone Safari: login, task CRUD, daysheet add/edit/delete, calendar load, logout, hard refresh on a nested route, and home-screen launch behavior

##### Milestone 8 — Pin Lists ✅

A list can be pinned so it always appears in the daysheet for the current day, even when it has no entries. The pin toggle lives only in the focused view, to the right of the pending task count. `POST /api/pin-list` sets the flag; `GET /api/daysheet` returns a `pinnedSections` array for pinned lists with no entries that day, which the frontend merges into the timeline grouping.

##### Milestone 9 — Flag Tasks

A task can be flagged as "planned for today" — a manual intent marker, independent of due date. Flagging is a plain boolean (`flagged`) that persists across days (no auto-clear); it is cleared automatically when the task is marked done. Flagged tasks sort to the top within their list/card in cards and focused views (existing relative order otherwise preserved), with a left border in `--accent` as the visual indicator. The toggle is right-click on the task row (no dedicated button — the row has no spare space for one); right-click's default browser context menu is suppressed. `POST /api/flag-task` sets it; `GET /api/state` normalizes missing `flagged` to `false` for legacy records.

- [X] Manual: right-click a task in cards/focused view flags it (border appears, task moves to top of its list/card); right-click again unflags it; marking a flagged task done clears the flag.

##### Milestone 10 — Batch Task Addition

Generates a numbered series of tasks in one go — the motivating case is start-of-term setup, e.g. `LEC 01`–`LEC 10` due weekly. Toggled inline from the existing single-task add row (no modal, no new route/view) since it's used rarely (a few times a term) and shouldn't add permanent weight to the everyday single-add flow.

**Name generation:** no template syntax. The typed starting name has its trailing number auto-detected via a `\d+$` match, preserving zero-padding width (`LEC 01` → prefix `"LEC "`, width `2`, start `1`); each subsequent task increments that number (`LEC 02`, `LEC 03`, …). If the name has no trailing number, fall back to appending `" 2"`, `" 3"`, etc.

**Due dates:** `due_i = start_due + i * interval_days` for `i` in `range(count)`. No catch-up/skip logic — if a computed date is invalid it's just a plain date.

**Skipping an occurrence** (e.g. week 6) is not a feature — generate the full run, delete the unwanted task manually afterward.

`add_task_series` in `server/services/tasks.py` builds the name sequence and due dates and writes all tasks in one `db.load`/`db.save`; `POST /api/add-series` exposes it. Frontend: `AddTaskForm.tsx` gains a `single`/`batch` mode toggle that reuses the name/date inputs and adds interval/count number inputs.

- [X] Manual: toggle batch mode, generate a series, confirm names/dates/count are correct; confirm the row wraps sensibly at normal width and at mobile width; confirm toggling back to single mode restores the normal add flow.

##### Milestone 11 — Recurring Tasks

A task can recur: on completion it logs to the daysheet as usual, but it never enters the done list — the completed occurrence is deleted and replaced by a fresh task row for the next occurrence (same name and list, new id, due date set to the prior occurrence's own due date plus the interval — falling back to today only if it had no due date — no catch-up/skip logic). Because each occurrence is deleted on completion, there's no "already done" state to undo (beyond deleting the daysheet entry) and no way to re-complete the same occurrence — the id is simply gone, so a repeat attempt fails with "not found" rather than needing a special same-day guard. Recurrence is created via a special mode of the existing batch-add row rather than a separate flow, since a recurring task is conceptually "batch add with unlimited entries" — generated lazily, one occurrence at a time, instead of all upfront. Adds `recurIntervalDays` to the task schema (see Database Schema above).

`add_task`/`edit_task`/`duplicate_task` gained `recurIntervalDays` handling; `done_task` and the new `skip_task` share a `_replace_with_next_occurrence` helper that deletes the completed/skipped row and spawns the next occurrence (due date rolled forward from the occurrence's own prior due date, not from today). `POST /api/skip-task` exposes skip. Frontend: `RepeatIcon` marks recurring tasks and toggles recurring mode in the batch-add row; `SkipIcon` is a third `taskLeft` button shown only on recurring, non-done rows, behind a `confirm()` dialog, using the default (non-colored) action-btn hover.

- [X] Manual: create a recurring task via batch mode's `∞`-style toggle, complete it, confirm it does NOT appear in the done list and instead a new pending task appears with due date rolled forward by the interval and a daysheet entry logged; confirm the repeat icon shows on the new occurrence; edit an existing task's interval via the edit row and confirm it takes effect on its next completion; duplicate a recurring task and confirm the copy keeps the interval; confirm two same-named tasks can each be completed independently on the same day; confirm the skip button only appears on recurring, non-done rows, confirms before acting, and advances the due date without logging a daysheet entry.

##### Milestone 12 — Description Checklists

Markdown-style checkboxes inside a task's description, with a matching progress indicator on the task row. No schema change — descriptions remain a plain text field; checkbox state is encoded in the text itself as GitHub-style `- [ ]` / `- [x]` lines.

`checkboxProgress()` / `CHECKBOX_LINE` in `client/src/lib/utils.ts` parse the description text; `TaskPanel.tsx`'s read-only view renders checkbox lines as live inputs (edit mode shows raw markdown); `TaskRow.tsx` shows a right-edge fill bar proportional to checked/total, colored by the task's due state (red overdue, pink today, accent upcoming or no due date — the same color the flag border and due label use). Every button in the row (done toggle and all action buttons) hovers in that same color too, via per-row `--due-color` / `--due-bg` variables set in `TaskRow.tsx` (not set on done rows, which fall back to the accent).

Recurring tasks start each occurrence with a clean checklist: `_replace_with_next_occurrence` (on both complete and skip) runs the description through `reset_checkboxes` in `server/services/utils.py`, which rewrites `- [x]`/`- [X]` lines to `- [ ]` (same pattern as `CHECKBOX_LINE`) and leaves all other text alone.

- [X] Manual: add `- [ ] ...` lines to a description, confirm they render as checkboxes only outside edit mode; click to check/uncheck and confirm the state persists after a refresh; confirm the row's right-edge progress bar fills correctly and stays clipped to the row's corners at 0%, partial, and 100% completion.

##### Milestone 13 — Accent Color Picker

The accent color is user-configurable and stored per-user on the server (`accentColor` in `~/.taskman/users/<email>/config.json`), so it follows the user across devices rather than living in `localStorage` like the light/dark theme. A new settings slot sits alongside the theme toggle, laid out as a full-width row like the other settings entries (same separator/hover as sound/theme/logout) with a small circular swatch centered inside, filled with the current `--accent` value; clicking it opens a native `<input type="color">`. Right-clicking the swatch resets `accentColor` to `null` (falls back to the theme's built-in default), mirroring the right-click-to-toggle pattern from Milestone 9. `--accent-bg` is derived from the picked hex by appending the same `1a` alpha suffix the built-in themes already use, so one control drives both tokens.

`GET /api/config` returns `accentColor`; `POST /api/config/accent-color` validates and persists a `#rrggbb` hex value, or clears it back to `null` when sent `null` (`require_hex_color` in `server/services/utils.py`). Frontend: `useAppData` fetches and exposes `accentColor` alongside `calendarUrl`, and a new `AccentPicker.tsx` (reusing `ThemeToggle.module.css`'s row styling) applies `--accent` / `--accent-bg` to `document.documentElement` (or clears the inline overrides on reset) and posts changes to the server.

- [X] Manual: open settings, click the new accent swatch, pick a color, confirm the UI's accent (focus outlines, flagged-task border, filter pill, etc.) updates immediately; refresh and confirm it persists; right-click the swatch and confirm it resets to the theme default and persists after refresh; log in from another browser/session for the same user and confirm the same accent color loads there.

##### Milestone 14 — Information Panel

A settings-menu button (another full-width row in `SettingsMenu`, alongside theme/sound/accent/logout) opens a reference panel covering the app's philosophy, its 3 main views, the group/list × date-range design, and the batch-add/recurring/flagging feature cluster — static, author-written content, not user data, so no server/API involvement at all. It reuses the `Panel` shell extracted in the previous milestone rather than `TaskPanel`, since the content model (fixed reference text vs. one task's live-edited description) is fundamentally different.

Content is a single scrollable panel, not true multi-page/tabbed navigation — the sections are independent reference topics (not a sequential narrative), so prev/next paging is the wrong metaphor, and separate mounted "pages" would add page-state for no real benefit. Instead, `renderMarkdown` (`client/src/lib/markdown.tsx`) gains two more constructs on top of the existing checkbox/raw-URL support: `#`/`##`/`###` headers (rendered as heading elements with a slugified `id`, doubling as anchor targets) and `[label](target)` links, where `target` starting with `#` triggers a `scrollIntoView` jump instead of the existing external-URL `<a target="_blank">` behavior. A sticky nav row of pills at the top of the panel is auto-generated from whichever header level is designated "section," so the nav and the content can't drift out of sync — no separately-authored nav data structure to maintain.

Math/symbol needs are handled by typing the Unicode characters directly (∩, ∪, ∈, ≤, etc. all render fine with zero tooling) rather than adding a LaTeX renderer — real equation layout (fractions, integrals) was explicitly ruled out as disproportionate to the actual need (occasional symbols, not typeset math), consistent with the earlier decision to hand-roll markdown parsing instead of pulling in a library.

Content lives in `client/src/content/information.md`, imported via Vite's `?raw` suffix (`import infoContent from '../content/information.md?raw'`) so it's an editable plain-text file in the repo rather than a JS string literal. The panel is read-only — no edit-mode toggle like `TaskPanel`, since this content isn't meant to be edited from the UI at all.

`#` (top-level) headers are the designated "section" level: `extractHeadings(text, 1)` in `client/src/lib/markdown.tsx` pulls their slugified id/label straight out of `information.md`, and `InfoPanelBody` renders one nav pill per section, sticky to the top of the panel's own scroll area.

- [X] `InfoButton` row added to `SettingsMenu` (after `AccentPicker`, before logout), opening a new `InfoPanel` built on the `Panel` shell — verified in a real browser session (settings → Information opens/closes correctly, layout matches `TaskPanel`).
- [X] `renderMarkdown` gains `#`/`##`/`###` header parsing (slugified `id`s) and `[label](target)` link syntax (`#anchor` scrolls within the panel, external URLs keep opening in a new tab) — verified in a real browser session (headers render, in-panel anchor jump scrolls without touching the URL, external link still opens with `target="_blank"`).
- [X] Auto-generated sticky nav-pill row at the top of the panel, built from the designated header level.
- [X] Manual: open the info panel from settings, click each nav pill and confirm it jumps to the right section; confirm external links still open in a new tab while `#anchor` links scroll within the panel; confirm the panel's own scrolling doesn't affect the rest of the page.

##### Milestone 15 — Next Event Pill

A pill in the topbar shows the current user's next upcoming Google Calendar event. Requires server-side Calendar API access to query events (rather than just embedding the calendar iframe as today) — the OAuth refresh token already retrieved at login (Milestone 5) should be reusable for this, scoped per-user like the rest of the app's data.

The pill shows exactly one of two things at a time, never both: the event's exact start time (e.g. "3:00 PM") normally, switching to a live countdown (e.g. "in 42 min") once the event is under an hour away.

`GET /api/next-event` (`server/api.py`) queries every calendar in the user's effective calendar list (`auth.effective_calendar_ids` — explicit `calendars` config, else the first 5 of `fetch_user_calendars`, matching `build_calendar_url`'s own fallback) via `events().list(singleEvents=True, orderBy="startTime", maxResults=10)`, filters out all-day events entirely (a small per-calendar lookahead so a calendar whose next couple of entries are all-day, e.g. a holiday, doesn't get skipped outright), and picks the earliest *timed* event across all of them, returning `{title, startIso, endIso, startTime, endTime}` — `startTime`/`endTime` are pre-localized 24-hour `"15.00"`-style strings (server owns timezone math, per the rest of the app), `startIso`/`endIso` are raw UTC timestamps the frontend uses for countdown/active-state math. Any `RefreshError` (dead/revoked token), missing refresh token, or no upcoming timed events resolves to `{"event": null}` rather than an error, so the pill just doesn't render.

`NextEventPill.tsx` (`client/src/components/Topbar/`) fetches independently of `useAppData`/`App.tsx` (self-contained, no props): polls every 60s, refetches on tab focus (`visibilitychange`), and schedules a one-off `setTimeout` fired exactly at the event's `endIso` so the pill advances to whatever's next the moment the current one ends — not `startIso`, since the event stays "the next event" for the frontend's own purposes while it's in progress. The pill cycles through three display states purely from `startIso`/`endIso` vs. the current time (no extra server round-trip): the `startTime`–`endTime` interval by default (accent-colored), a live countdown once under the 1-hour-to-start threshold, and an active indicator (pink, matching the `due-today` color) for the window between start and end. A 30s tick re-renders this derived state without re-fetching.

`fetch_next_event` keeps every timed event in its per-calendar lookahead (not just the first) so it can also report `hasOverlap`: true if any other candidate — same calendar or a different one — starts before the shown event's `endIso`. No details about the overlapping event are exposed, just the boolean; the frontend renders a second `CalendarIcon` behind the first, offset diagonally toward the bottom-right at reduced opacity (`.iconStack`/`.icon`/`.iconBehind` in `NextEventPill.module.css`), as a pure presence indicator.

`fetch_next_event` also returns the event's local `date` (`YYYY-MM-DD`, via `local_date_from_storage`), which `NextEventPill` passes to an `onOpenDay` prop when clicked (the pill is a `<button>`). `App.tsx` wires that through `Topbar`'s `onOpenDayCalendar` into the same `sidePanel` state `TaskPanel`/`InfoPanel` already share, as a third variant (`{ type: 'day-calendar'; date }`) — so it reuses the one persistent `Panel` shell rather than mounting a separate one; `DayCalendarPanelHeader` is a static "Schedule" title, not date-derived. `DayCalendarPanel.tsx` (`components/Panel/`) swaps the existing `calendarUrl`'s `mode=WEEK` for `mode=AGENDA` (labeled "Schedule" in Google Calendar's own UI — same thing, the embed API just kept the old name) and appends a `dates=<date>/<date+1>` range. Google's embed API has no true single-day grid mode — `AGENDA` scoped to one real day is the closest available equivalent, rendering as a scrolling event list rather than an hourly grid. A *zero-length* range (`date/date`, tried first) renders a blank iframe instead of an error, hence the `+1` day.

Candidates more than `MAX_DAYS_AWAY` (6) days out are dropped entirely during collection in `fetch_next_event` — the pill never surfaces anything beyond the coming week, so a sparse calendar with nothing sooner just shows no pill rather than jumping to something a month out. Within that window, `fetch_next_event` derives `dayLabel` from `date` vs. `today_in_timezone(tz_name)`: `null` for today (no indication needed), `"Tmr"` for tomorrow, a 3-letter weekday (`"Wed"`) for 2–6 days out — no full-date fallback needed since farther events are filtered out before this point. `NextEventPill` prepends it (plus a trailing space) to whichever text is on the time line — the `start – end` interval or the countdown — except while `isActive`, since an in-progress event is always today by construction (`dayLabel` would be `null` there anyway).

- [X] Server: endpoint that fetches the authenticated user's next upcoming event from the Google Calendar API
- [X] Frontend: topbar pill rendering the next event's title + start time, switching to a live countdown display under the 1-hour threshold, refetched on interval/focus so it doesn't go stale
- [X] Overlap detection: `hasOverlap` flag on the fetched event, surfaced as a second calendar icon offset behind the first (no event details exposed, just presence)
- [X] Manual: confirm the pill shows the exact time while the event is over an hour away, switches to a live-updating countdown once under an hour, updates after the current event passes, and degrades gracefully with no upcoming events or no calendar access
- [X] Click-to-expand: clicking the pill opens a `Panel` with a day-view Google Calendar iframe (reusing the existing embed approach from `CalendarView`, just a day-scoped view) rather than building a separate day-events list from the Calendar API

##### Milestone 16 — MCP Server

Exposes Taskman to the user's AI agents as a custom MCP connector (e.g. claude.ai custom connectors), so an agent can read and manage tasks on the user's behalf. Mounted inside the existing Flask app at `/mcp` (same process, domain, gunicorn/nginx deploy — no new service), calling the functions in `server/services/` and `server/db.py` directly rather than going over HTTP, so validation, timezone logic, and per-user scoping stay in one place.

**Auth:** MCP OAuth 2.1 (authorization-code + PKCE, dynamic client registration, protected-resource/authorization-server metadata discovery). The authorization step reuses the existing Google login (Milestone 5) to identify the user, then issues an access/refresh token pair bound to that user's email; the MCP endpoint resolves the token to the same `~/.taskman/users/<email>/` scope as session-backed requests. `/mcp` and the OAuth discovery/token endpoints are exempt from the session-cookie `require_auth` and use bearer-token auth instead. Tokens are stored server-side (hashed) per user and revocable.

**Permissions:** the consent screen lets the user grant `read` only, `read` + `write`, or `read` + `write` + `delete`. Scopes are cumulative-opt-in (`delete` requires `write`), and read-only is a fully supported configuration, not a degraded one. Scopes are enforced server-side on every tool call: tools outside the granted scopes are not just hidden from the token, they are rejected if invoked.

**Tools (initial set):** `read` scope — list lists/groups, list tasks (filter by list/group/due range/flagged/done), get a task (incl. description), get daysheet for a date. `write` scope — add task, edit task, mark done, skip (recurring), flag, set description, log daysheet entry, continue task. `delete` scope — delete task, delete list, delete group, delete daysheet entry; kept in its own scope so write access never implies destructive access.

**Implementation:** `server/mcp_routes.py` is a Flask blueprint registered by `create_app` (the official `mcp` SDK is ASGI-only, so the small stateless streamable-HTTP JSON-RPC surface — `initialize`, `ping`, `tools/list`, `tools/call`, notifications, batches — is hand-rolled; `GET /mcp` returns 405 since there is no SSE stream). It serves `/mcp`, discovery (`/.well-known/oauth-protected-resource[/mcp]`, `/.well-known/oauth-authorization-server`), `/oauth/register`, `/oauth/authorize` (GET consent page / POST decision, CSRF-protected, unauthenticated users are bounced through the existing Google login and returned to the same authorize URL), `/oauth/token` (authorization_code with mandatory S256 PKCE, and rotating refresh_token), `/oauth/revoke`, plus session-authenticated `GET /api/mcp/connections` and `POST /api/mcp/revoke`. Bearer-token endpoints send permissive CORS headers; session endpoints do not. `server/services/mcp_oauth.py` is the file-backed store (`~/.taskman/mcp_oauth.json`, flock-guarded, mode 0600): clients, single-use 10-minute codes, and token records keyed to the user's email — codes and tokens are stored only as SHA-256 hashes (access 1h, refresh 30d). Redirect URIs must be `https`, loopback `http`, or a custom scheme, and must match the registered value exactly; an invalid `client_id`/`redirect_uri` renders an error page instead of redirecting. `server/services/mcp_tools.py` holds the tool registry (each tool declares its scope) and dispatch: `tools/list` advertises only granted tools, and `tools/call` re-checks scope so an out-of-scope call returns an `isError` result without touching data. Tools: `list_lists`, `list_tasks`, `get_task`, `get_daysheet` (read); `add_task`, `edit_task`, `complete_task`, `skip_task`, `flag_task`, `set_task_description`, `log_entry`, `continue_task` (write); `delete_task`, `delete_list`, `delete_group`, `delete_daysheet_entry` (delete). Frontend: a plug-icon `McpButton` in the settings panel's icon row (Milestone 18) shows `McpPanel.tsx` below the row. It is wordless: one line per agent with the standard ✕ delete `action-btn` (same as the sidebar's delete buttons, confirm on click) on the left, the agent name, and a right-aligned capsule split by separators into `R | W | X` (read / write / delete; the granted levels use the accent color on `--accent-bg`, inactive ones are `--text-3`, cumulatively, with the full label in the tooltip). Its rows share the `listContent` / `listRow` pattern in `Panel.module.css` with the Appearance view: rows have no padding of their own (so the first row is flush with the panel's padding and there is no side padding), the container's gap supplies the spacing, and each divider is a hairline drawn by a `::before` in the middle of the gap. All sizes, radii and colors come from the `style.css` tokens; its dividers and capsule outline use `--divider` (same as `--border` in light themes, lighter in dark so lines stay visible on the panel).

- [x] MCP endpoint mounted at `/mcp` in the Flask app (streamable HTTP transport) with a tool registry that maps to service functions
- [x] OAuth 2.1 server: discovery metadata, dynamic client registration, authorize (Google login + scope consent), token + refresh, revocation
- [x] Scope enforcement (`read` / `write` / `delete`) on every tool call, with per-user token storage
- [x] Read, write, and delete tools implemented over existing services, with unit tests for auth, scope enforcement, and each tool
- [x] Settings UI to view/revoke connected agents
- [ ] Manual: add Taskman as a custom connector in claude.ai, complete the OAuth flow granting read only and confirm write and delete tools are refused; re-grant with write and confirm add/done/log work and appear in the web UI but delete is refused; re-grant with delete and confirm deletes work; revoke and confirm the agent loses access

##### Milestone 17 — AI Breakdown

A brain button in the task panel header turns a task's unorganized brainstorm text into an actionable breakdown of subtasks. It sits to the left of the close button, so it is available in both the read-only and edit views (the textarea only exists in edit mode) and shares one fixed slot with its undo counterpart. A click replaces the description in one step — no preview — with a single-level undo as the safety net.

**What the model does:** the description is the user's own writing, which is either messy brainstorm notes, a request for something to be produced (e.g. "list common fortnightly tasks"), or a mix. For brainstorm notes it restructures and never discards: actionable items become `- [ ]` lines (sub-steps nested by indentation), non-actionable content (context, links) stays as plain text, already-ticked `- [x]` items stay ticked, and it must not add tasks the notes do not imply. For requests and vague goals it fulfils them by generating up to about 10 concrete subtasks (using the task name and context), replacing the request line rather than turning it into a checkbox. Input is the task name, list and group name, due date, and the current description. If nothing is actionable (pure reference text) the description is left unchanged, the undo slot is not touched, and the button shakes. Treating requests inside the description as instructions is safe because the output only ever lands in that same description (no tools or side effects).

**Undo (local):** the undo lives in `localStorage`, keyed by task id as `{before, after}` (pre-AI text and AI output), so no schema change and no server involvement. The rule is a plain derived check: the button shows **Revert** when an entry exists and the current description is exactly equal to `after`, and the brain otherwise. Any edit — including ticking a checkbox — therefore swaps the button back to the brain, and undoing the edit (text matches `after` again) brings Revert back; nothing is deleted on divergence. Revert saves `before` through the existing `task-description` route and deletes the entry. The slot is single-level per task — a new AI run overwrites it. Tradeoff accepted: the undo is per-browser, so it does not follow the user across devices and is lost if site data is cleared; since the AI result is already saved to the server, the only thing at risk is the ability to restore the original text. All `localStorage` access is wrapped in try/catch and the feature degrades to "no undo" if storage is unavailable.

**Backend:** `POST /api/task-breakdown` (`{taskId}`) is stateless and read-only: it calls the Anthropic API with `ANTHROPIC_API_KEY` (model `claude-haiku-5-5`: fast and cheap for a short restructuring job), validates the output (only checkbox lines and plain text, length-capped; on any failure it returns an error and the description is untouched) and returns the proposed text. The frontend stores the undo entry and then saves the new description through the existing `task-description` route, so there is no new write path. A small per-user rate limit guards against a stuck button or script running up usage. `GET /api/config` gains `aiEnabled` (key present) so the frontend hides the button when the server has no key. Task text is sent to Anthropic's API only when the button is clicked; the deploy README notes this.

**Frontend:** `TaskPanelHeader` gains the brain/revert button, styled by composing the panel's `closeBtn` so it matches the close button's size, colors, and hover scale. It is wordless: a spinner icon replaces the icon while a request is in flight, a brief shake means "nothing to organize", and a shake plus red flash means an error (tooltips carry the explanation). Brain icon: Lucide "brain" geometry on a 24-unit grid; undo-arrow icon with a "Revert to original" tooltip. It is disabled while the description is empty or has unsaved edits (the debounced save must flush first so the model never sees stale text), and hidden when `aiEnabled` is false. If the model returns the text unchanged ("nothing to organize"), no undo entry is written and the panel says so.

**Implementation:** `server/services/breakdown.py` — `generate_breakdown` is a plain function that raises `ServiceError` (not `service()`-wrapped, since it returns data); `NotConfigured` maps to 503 and `RateLimited` to 429 in the route. The prompt passes task name/list/group/due in a `<context>` block and the description in `<notes>` (treated as data, not instructions); echoed context lines and code fences are stripped from the output, and a result with no checkbox lines (or identical text) is reported as unchanged. Limits: 20k chars in/out, 10 calls per user per 10 minutes (in-memory, per gunicorn worker). Frontend: `TaskPanelHeader` owns the brain/revert button, `lib/breakdownUndo.ts` is the `localStorage` undo store, and `lib/descriptionDraft.ts` is a tiny shared store marking an unsaved description edit so the header can disable the button until the debounced save lands. `TaskPanelBody` now adopts server-side description changes (AI result, revert) unless the user is editing or has an unsaved edit.

**Interactions:** works with recurring tasks — the generated checklist resets on every occurrence, so a one-off brainstorm becomes a reusable routine. MCP agents see the final description like any other.

- [x] Server: `anthropic` dependency and `generate_breakdown` service (prompt, output validation, rate limit), wrapped with `service()` and unit tested with the API client mocked (happy path, nothing-to-organize, invalid output, missing key, rate limit)
- [x] Server: `POST /api/task-breakdown` and `aiEnabled` in `/api/config`
- [x] Frontend: header button (brain ⇄ revert) with loading, disabled, and hidden states; local undo store (`{before, after}` per task id, shown while the description equals `after`); types and `api.ts` updated; lint and build pass
- [x] Docs: deploy README gains `ANTHROPIC_API_KEY` (the Information panel is still a placeholder, so its mention of the feature waits for that content)
- [x] Manual: paste a messy brainstorm, click the brain and confirm the checklist replaces it; edit a word or tick a box and confirm the button returns to the brain, then undo that edit and confirm Revert comes back; revert and confirm the original text is restored exactly and persists after refresh; confirm Revert survives a refresh but not a different browser; remove the key and confirm the button disappears; confirm a recurring task's next occurrence starts with the checklist unchecked

##### Milestone 18 — Settings Panel

Replaces the gear's dropdown (`SettingsMenu`, a fixed-height pill that clipped once it held six items) with a regular side panel. The gear is now a plain toggle button in the topbar (accent-highlighted while open); clicking it opens a `settings` variant of the single persistent `Panel` shell, so the same open/close animation, resizing, and Escape handling apply. This supersedes the "row in the settings dropdown" placement described in Milestones 13, 14 and 16 — the controls themselves are unchanged.

The panel's header is one bordered capsule of icon buttons separated by hairlines (`--divider`; `SettingsPanelHeader`): **views** — Information, Connected Agents and Appearance (a paintbrush) — and **actions** — sound and sign-out (with a confirm). The capsule is centered and compact when it fits on one line (same `--r` corner radius as the task containers). When the header is too narrow for one line, a container query (`@container (max-width: 226px)`, i.e. five buttons plus borders) switches it to a grid of equal cells (three columns) rather than letting one button wrap alone — revisit both numbers if the number of buttons changes (at the minimum panel width it still fits on one line). Hairlines are `box-shadow`s on each button, with the capsule's `overflow: hidden` clipping the outer-edge ones, and a left padding equal to the close button keeps it truly centered. The close button is anchored to the top of the `Panel` header and centered on its first line: the shell reads a `--header-first-line` variable (default: a single-line title) that a panel can override through the `headerFirstLine` prop — settings passes the capsule's row height so the ✕ lines up with the first row even when the capsule wraps. Clicking a view button shows its existing body component (`InfoPanelBody`, `McpPanelBody`) below the row and highlights the button; clicking it again deselects it. Actions act in place without changing the selected view. With no view selected the area below the row is intentionally empty. The selected view lives in `App.tsx` state (not persisted), and the `info` / `mcp` side-panel variants were folded into the single `settings` variant, so those views no longer have their own titles.

Theme and colors are applied by the app shell, not by their controls (which now only mount while the panel is open): `lib/theme.ts` applies the stored theme in `main.tsx` before the first render (no light flash), and `App.tsx` applies the server's `accentColor`, `pastColor` and `todayColor` in effects (Milestone 20).

Tradeoff: settings and the task panel now share the one side panel, so opening settings replaces an open task (and selecting a task replaces settings) — theme/sound/accent can no longer be changed while a task is open.

- [X] Settings panel with the icon row, view switching, and active states; `SettingsMenu` removed — verified in headless Chrome against a mock backend at narrow (wraps centered) and wide (single line) widths, in light and dark themes
- [ ] Manual: confirm the gear toggles the panel, the row wraps and centers sensibly at your usual panel width and on mobile, each view opens/closes, and theme/sound/accent/sign-out work from inside the panel

##### Milestone 19 — Panel Back Button

A back button at the left of the panel's header that returns to the previous panel content. The panel is currently a single slot (`sidePanel` in `App.tsx`: a task, settings, or the day schedule), so opening something replaces what was there with no way back; this adds a history stack so the panel can be navigated like a small browser.

**History model:** `sidePanel` becomes a stack of entries (`{type:'task', taskId} | {type:'settings', view} | {type:'day-calendar', date}`) whose top is the content shown; the settings view moves into the settings entry (it is currently separate `settingsView` state). Opening any content pushes an entry, with two exceptions: re-opening the entry already on top is a no-op, and the stack is capped (about 20, oldest dropped). Each settings view switch counts as its own step — opening Information, then Connected Agents, then pressing Back returns to Information, then to the empty settings state, then to whatever was open before settings. Deselecting the active view (clicking its button again) is also an entry (`view: null`). Back pops the top entry; if an earlier entry points at a task that no longer exists (deleted, or a recurring task replaced by its next occurrence under a new id), Back skips it, and if nothing valid is left the panel closes.

**Lifetime:** history is cleared whenever the panel closes — the ✕ button, Escape, the gear toggling settings off, or a route change (`closeDetailImmediate` already resets the panel on navigation) — so every opening starts fresh. **Escape is unchanged:** it closes the whole panel (and clears history); Back is an explicit button only.

**UI:** the `Panel` shell takes an `onBack` prop; when provided (only while there is somewhere to go back to — `canGoBack`: at least one *valid* entry below the top) it renders a back button (`ArrowLeftIcon`, reusing `closeBtn` so it matches the close and AI buttons; all three header buttons are `--panel-btn-w` = 20px boxes with 16px icons / a `--fs` ✕, and every piece of header centering math uses that token) at the left of the header, with the same top-anchored, first-line-centered alignment as the right-hand actions container (`--header-first-line`). The title/settings-capsule centering reserves left padding equal to the right-hand actions; the shell sets `--leading-w` (button plus gap) on the header when the back button is present and those headers subtract it from their balancing padding, so the centerline is identical whether or not the button is shown (left-aligned headers such as the day schedule simply flow after the button). Content swaps via Back reuse the persistent `Panel`, so no entrance animation replays. Back matters most in the narrow/mobile full-takeover layout, where the panel covers the page.

**Implementation:** `lib/panelHistory.ts` holds the pure stack helpers (`pushEntry` with top-dedupe and a cap of 20, `goBack` which pops past invalid entries, `canGoBack`); `App.tsx` keeps `panelStack: PanelEntry[]` (the top is the displayed content — what used to be `sidePanel`; the separate `settingsView` state is gone, the view lives in the settings entry). The gear closes settings when it is already showing and otherwise pushes a settings entry; each settings view switch pushes another. An effect clears the whole stack whenever the panel closes for any reason (including the shown task vanishing from the data), and `closeDetailImmediate` clears it on route changes.

- [x] State: replace the single `sidePanel` with a history stack in `App.tsx` (settings view folded into its entry; push with dedupe and cap; clear on close and route change; skip entries for tasks that no longer exist)
- [x] `Panel` shell: `onBack` prop rendering the back button, aligned like the actions container; hidden when there is nothing to go back to
- [x] Verify title and settings-capsule centering is unchanged with and without the back button — verified in headless Chrome against a mock backend (task A → task B → Back; settings → Information → Connected Agents → Back → Back)
- [ ] Manual: open task A then task B and press Back to return to A; open settings, then Information, then Connected Agents, and step back through each; confirm Escape and ✕ close the whole panel and reopening starts with no back button; delete a task that is in history and confirm Back skips it; confirm the layout on mobile

##### Milestone 20 — Configurable Due Colors & Appearance View

The three due-date colors are user-configurable: **past** (overdue), **today**, and **future** — and future is the app accent, so there are three colors in total (the existing Milestone 13 accent picker is the "future" color). They are stored per-user on the server like the accent (`pastColor` and `todayColor` next to `accentColor` in `~/.taskman/users/<email>/config.json`, `null` = default) and follow the user across devices. `GET /api/config` returns all three; `POST /api/config/due-color` (`{which: "past" | "today", color: "#rrggbb" | null}`, validated with `require_hex_color`) sets or clears one; the accent keeps its own `/api/config/accent-color` route.

Colors are applied through dedicated tokens, not by overriding `--red`/`--pink` (red also marks errors such as a failed AI breakdown): `style.css` defines `--due-past` / `--due-today` (plus `-bg` tints) defaulting to red/pink, and the due labels (`DueDate.module.css`), the task-row flag border / progress bar / button hovers (`TaskRow.tsx`) and the next-event pill's active state all use them. `lib/theme.ts`'s `applyDueColors` (called from `App.tsx`) writes or removes the inline overrides on `<html>`, using the same `1a` alpha suffix for the `-bg` tint. As with the accent, a custom color applies to both light and dark themes.

UI: a new **Appearance** view (paintbrush button, replacing the old accent swatch in the settings capsule) is a list of rows separated by dividers, like Connected Agents, each with a squared control (`--control-w` = 35px, `--r-sm` corners like the other list components) on the left and its name beside it: "Dark Mode" with the `ThemeToggle` (moved here from the capsule), then "Future Tasks", "Today's Tasks" and "Past Tasks", each name drawn in the color it controls (via the task rows' own due classes) next to a `ColorSwatch` (a square button holding a colored circle). Tooltips name the controls. Clicking a swatch opens the native color picker, seeded with the color in effect (`cssColorToHex` resolves the `oklch()` defaults to hex); right-clicking resets it to the default. The capsule now has five buttons: Information, Connected Agents, Appearance, sound, sign-out.

- [X] Server: `pastColor` / `todayColor` config, `POST /api/config/due-color`, `GET /api/config` fields, with tests (update, clear, wrong key, invalid hex)
- [X] Frontend: `--due-past` / `--due-today` tokens used everywhere the due colors appear; `applyDueColors`; Appearance view with three swatches and the theme toggle; paintbrush button; capsule down to five buttons — verified in headless Chrome against a mock backend with default and custom colors in light and dark themes
- [ ] Manual: open Appearance, pick a color for each swatch and confirm the due labels, flag border, progress bar and next-event pill update immediately and persist after a refresh and in another browser; right-click each swatch to reset it; toggle dark mode from the panel

##### Future

- make sure back button is differnet from breadown revert button
- organize agents.md
- Native calendar (or at least a visual wrapper)
- Daysheet analytics - skip days with no daysheet entry
- Screen mates - overlay at the bottom right corner - get fed and grow/transform as we complete tasks - need animations - avatar store in the future?
- Drag and drop to move tasks in group view?
