import { useState } from 'react';
import type { CSSProperties, KeyboardEvent } from 'react';
import { CalendarIcon, CheckIcon, ContinueIcon, DeleteIcon, DuplicateIcon, EditIcon, MoveIcon, NoteIcon, RepeatIcon, SkipIcon } from '../icons';
import { API } from '../../lib/api';
import { checkboxProgress } from '../../lib/markdown';
import { useSelectedTaskId } from '../../lib/selectedTask';
import { MAX_TASK_NAME_LENGTH, cx, formatDue, isRecurring, openDatePicker, sortByName, weekdaySummary } from '../../lib/utils';
import dueStyles from './DueDate.module.css';
import styles from './Tasks.module.css';
import type { TaskRowProps } from './Tasks.shared';
import { WeekdayPicker } from './WeekdayPicker';

const submitOnEnter =
  (save: () => void, cancel: () => void) =>
  (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') save();
    if (e.key === 'Escape') cancel();
  };

const SaveAction = ({ onClick }: { onClick: () => void }) => (
  <div className={styles.taskRight}>
    <button className="action-btn sav" title="Save" onClick={onClick}>
      <CheckIcon />
    </button>
  </div>
);

export const TaskRow = ({ data, task, listName, act, openDetail }: TaskRowProps) => {
  const selected = useSelectedTaskId() === task.id;
  const [mode, setMode] = useState<'view' | 'edit' | 'move'>('view');
  const [name, setName] = useState(task.name);
  const [due, setDue] = useState(task.due || '');
  const [recur, setRecur] = useState(String(task.recurIntervalDays ?? ''));
  const [weekdays, setWeekdays] = useState<number[]>(task.recurWeekdays ?? []);
  const [newList, setNewList] = useState(listName);
  const [toggling, setToggling] = useState(false);

  const toggleDone = async () => {
    if (toggling) return;
    setToggling(true);
    await act(task.doneAt ? API.undo : API.done, { taskId: task.id });
    setToggling(false);
  };
  const dueInfo = task.due ? formatDue(task.due, data.today) : null;
  const progress = checkboxProgress(task.description);
  // Due-state color, shared by the flag border, the progress bar and the button
  // hovers so they all match the due label.
  const dueColorVar =
    dueInfo?.cls === 'due-overdue'
      ? '--due-past'
      : dueInfo?.cls === 'due-today'
        ? '--due-today'
        : dueInfo?.cls === 'due-upcoming'
          ? '--accent'
          : null;
  const rowStyle: CSSProperties = {
    ...(dueColorVar && !task.doneAt
      ? ({ '--due-color': `var(${dueColorVar})`, '--due-bg': `var(${dueColorVar}-bg)` } as CSSProperties)
      : {}),
    ...(task.flagged && dueColorVar ? { borderLeftColor: `var(${dueColorVar})` } : {}),
  };

  // The open task keeps its wash while it is being edited or moved, like the plain row.
  const selectedClasses = cx(selected && styles.selected, selected && !task.due && styles.undated);

  const saveEdit = async () => {
    const newName = name.trim();
    if (!newName) return;

    // A weekday task keeps repeating by weekday and needs at least one day left.
    if (task.recurWeekdays && weekdays.length === 0) return;

    const recurTrimmed = recur.trim();
    await act(API.edit, {
      taskId: task.id,
      newName,
      due: due || null,
      ...(task.recurWeekdays
        ? { recurWeekdays: weekdays }
        : { recurIntervalDays: recurTrimmed ? Number(recurTrimmed) : null }),
    });
    setMode('view');
  };

  const saveMove = async () => {
    if (newList && newList !== listName) {
      await act(API.moveTask, { taskId: task.id, newList });
    }

    setMode('view');
  };

  if (mode === 'edit') {
    return (
      <div className={cx(styles.taskRow, styles.taskEditRow, selectedClasses)} style={rowStyle} data-task-edit="">
        <div className={styles.taskLeft} />
        <div className={styles.taskEditBody}>
          <input
            autoFocus
            autoComplete="off"
            className={styles.taskEditName}
            maxLength={MAX_TASK_NAME_LENGTH}
            value={name}
            onChange={e => setName(e.target.value)}
            onKeyDown={submitOnEnter(saveEdit, () => setMode('view'))}
          />
          <input
            className={styles.taskEditDue}
            type="date"
            value={due}
            onChange={e => setDue(e.target.value)}
            onClick={openDatePicker}
          />
          {task.recurWeekdays && (
            <div className={styles.taskEditRecurGroup} title="Repeat weekly on these days">
              <CalendarIcon className={styles.taskEditRecurIcon} />
              <WeekdayPicker value={weekdays} onChange={setWeekdays} compact />
            </div>
          )}
          {task.recurIntervalDays && (
            <label className={styles.taskEditRecurGroup} title="Repeat every N days">
              <span className={styles.taskEditRecurLabel}>↻</span>
              <input
                className={styles.taskEditRecur}
                type="number"
                min={1}
                placeholder="—"
                value={recur}
                onChange={e => setRecur(e.target.value)}
              />
            </label>
          )}
        </div>
        <SaveAction onClick={saveEdit} />
      </div>
    );
  }

  if (mode === 'move') {
    return (
      <div className={cx(styles.taskRow, styles.taskMoveRow, selectedClasses)} style={rowStyle} data-task-edit="">
        <select
          autoFocus
          className={styles.taskMoveSelect}
          value={newList}
          onChange={e => setNewList(e.target.value)}
        >
          {sortByName(data.lists).map(list => (
            <option key={list.id} value={list.name}>
              {list.name}
            </option>
          ))}
        </select>
        <SaveAction onClick={saveMove} />
      </div>
    );
  }

  return (
    <div
      className={cx(styles.taskRow, task.doneAt && styles.done, task.flagged && styles.flagged, selectedClasses)}
      style={rowStyle}
      onContextMenu={e => {
        e.preventDefault();
        act(API.flagTask, { taskId: task.id, flagged: !task.flagged });
      }}
    >
      <div className={styles.taskLeft}>
        <button
          type="button"
          className={styles.taskCheck}
          title={task.doneAt ? 'Mark pending' : 'Mark done'}
          disabled={toggling}
          onClick={toggleDone}
        >
          <svg
            className={styles.taskCheckSvg}
            width="9"
            height="9"
            viewBox="0 0 16 16"
            fill="none"
            stroke="#fff"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M3 8.5l3 3L13 5" />
          </svg>
        </button>
        {!task.doneAt && (
          <button
            className="action-btn cnt"
            title="Log continue"
            onClick={() => act(API.continue, { taskId: task.id })}
          >
            <ContinueIcon />
          </button>
        )}
        {!task.doneAt && isRecurring(task) && (
          <button
            className="action-btn skp"
            title="Skip"
            onClick={() => {
              if (confirm(`Skip this occurrence of "${task.name}"?`)) {
                act(API.skipTask, { taskId: task.id });
              }
            }}
          >
            <SkipIcon />
          </button>
        )}
      </div>

      <button type="button" className={styles.taskBody} onClick={() => openDetail(task)}>
        <div className={styles.taskNameRow}>
          <span className={styles.taskName}>{task.name}</span>
          {(task.description || isRecurring(task)) && (
            <div className={styles.taskIcons}>
              {isRecurring(task) && (
                <span className={styles.repeatWrap} title={task.recurWeekdays ? `Every ${weekdaySummary(task.recurWeekdays)}` : `Every ${task.recurIntervalDays} days`}>
                  <RepeatIcon className={styles.repeatIcon} />
                </span>
              )}
              {task.description && <NoteIcon className={styles.noteIcon} />}
            </div>
          )}
        </div>
        {dueInfo && (
          <span className={cx(styles.taskDue, dueInfo.cls && dueStyles[dueInfo.cls])}>
            {dueInfo.label}
          </span>
        )}
      </button>

      <div className={styles.taskRight}>
        <div className={styles.taskEditActions}>
          <button className="action-btn mov" title="Move to list" onClick={() => setMode('move')}>
            <MoveIcon />
          </button>
          <button className="action-btn edt" title="Rename" onClick={() => setMode('edit')}>
            <EditIcon />
          </button>
        </div>
        <div className={styles.taskEditActions}>
          <button
            className="action-btn dup"
            title="Duplicate"
            onClick={() => act(API.duplicate, { taskId: task.id })}
          >
            <DuplicateIcon />
          </button>
          <button
            className="action-btn del"
            title="Delete"
            onClick={() => {
              if (confirm(`Delete "${task.name}"?`)) {
                act(API.delete, { taskId: task.id });
              }
            }}
          >
            <DeleteIcon />
          </button>
        </div>
      </div>

      {progress && (
        <div className={styles.taskProgress} title={`${progress.done}/${progress.total} subtasks done`}>
          <div
            className={styles.taskProgressFill}
            style={{
              height: `${(progress.done / progress.total) * 100}%`,
              ...(dueColorVar ? { background: `var(${dueColorVar})` } : {}),
            }}
          />
        </div>
      )}
    </div>
  );
};
