# Philosophy
Taskman keeps what you need to do, what you did, and where you need to be in one place.

- Simple: lists, dates and a daily log. No priorities, tags or sharing.
- Explicit: you decide what matters and when. Nothing is planned for you.
- Private: your data is separate from every other account.

A typical day: flag what you plan to do, work through it, and let the daysheet record what happened.

# Lists
Every task belongs to one list, such as a course or a project. Lists can be placed in a group, such as a semester.

- Create, rename, move and delete lists and groups from the sidebar. List and group names can be up to 15 characters.
- Deleting a list deletes its tasks. Deleting a group keeps its lists.
- Pin a list, from the top right of its page, to always show it on the daysheet, even with nothing logged.

# Tasks
The Tasks page shows every list as a card. Open a list to add tasks or see completed ones.

| Filter | Shows |
|---|---|
| All | Every task |
| Week | Tasks due within 7 days |
| Day | Tasks due today |

Overdue and flagged tasks always appear, whichever filter is on.

- Tick a task to complete it. Untick it under "show done" to bring it back.
- Hover over a task to continue, rename, reschedule, move, duplicate or delete it.
- Task names can be up to 50 characters.
- Right-click a task to flag it for today. Flagged tasks move to the top of their list until done.

## Adding several at once
Press the stack icon beside "Add task" for more options.

- Batch: enter a name, start date, days between (↻) and count (×). "LEC 01" becomes LEC 01, LEC 02, LEC 03 and so on.
- Days of the week: press ↻ to turn it into a calendar and pick days (Monday first) instead of a gap. A batch then lands on the next chosen days.
- Recurring: press × to turn it into ∞ and repeat a task every ↻ days. Press ∞ to go back to a count. With days of the week it repeats every week on those days. Completing it creates the next one. Skipping does the same without logging it.
- Changing a repeat: edit the task and press ↻ (or the calendar) to switch between every N days and days of the week. Clear the number, or untick every day, to stop it repeating.

## Descriptions
Click a task to open its description, then click the text to edit. Changes save automatically.

| Start a line with | You get |
|---|---|
| - [ ] | A checkbox |
| - | A bullet |
| # | A heading |
| --- | A divider |

Links become clickable. For a table, write a header row between pipes, then a divider row made of dashes between pipes, then one row per line.

- Checkboxes fill a progress bar on the task. They reset each time a recurring task repeats.

## AI breakdown
Write rough notes or a request in the description, then press the brain icon to turn it into a checklist. The icon is dimmed when AI isn't set up.

- Press the undo arrow to restore your text. It is available until you edit the result, and only in the same browser.
- The task's name, list, group, due date and description are sent to Anthropic, only when you press the button.

# Daysheet
A record of each day, grouped by list or group.

- Completed tasks are logged automatically.
- Continue logs that you worked on a task without finishing it.
- Use the form at the bottom to log anything else. Entries can be up to 50 characters.
- Use the arrows to change day, or click the date to pick one.

# Calendar
Your Google Calendars, shown inside Taskman. Make changes in Google Calendar.

- The pill at the top shows your next timed event within the week. It counts down during the last hour, then shows "Now".
- A second icon on the pill means another event overlaps. Click the pill to see that day's schedule.

# Agents
Let an AI assistant such as Claude work with your tasks and daysheet. Add this address as a custom connector, then sign in and choose its access:

https://taskman.website/mcp

| Access | Lets the agent |
|---|---|
| R | Read your lists, tasks and daysheet |
| W | Also add, edit and complete tasks, and log to the daysheet |
| X | Also delete tasks, lists, groups and daysheet entries |

To see connected agents or remove their access, open Connected Agents from Settings.

# Settings
- Appearance: switch between light and dark mode, and choose the colors for future, today's and past tasks. Right-click a color to reset it. The future color is also the app's accent color.
- Sound: turn completion sounds on or off.
- Export: choose Download your data to save all your lists, tasks and daysheet as a JSON file. It doesn't include your Google sign-in or connected agents.
- Panel: drag its left edge to resize it. Use the arrows to go back and forward, and ✕ or Esc to close it. On desktop it stays open as you switch pages, returning to its normal width if it was full-width.
- Phone: add Taskman to your home screen to use it like an app.
