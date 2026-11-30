import { useState } from 'react';
import { CalendarIcon, LayersIcon, PlusIcon, RepeatIcon } from '../icons';
import { API } from '../../lib/api';
import { cx, MAX_TASK_NAME_LENGTH, MSG, openDatePicker } from '../../lib/utils';
import { WeekdayPicker } from './WeekdayPicker';
import styles from './Tasks.module.css';
import type { Action } from './Tasks.shared';

type AddTaskFormProps = {
  listName: string;
  act: Action;
};

export const AddTaskForm = ({ listName, act }: AddTaskFormProps) => {
  const [mode, setMode] = useState<'single' | 'batch'>('single');
  const [recurring, setRecurring] = useState(false);
  const [name, setName] = useState('');
  const [due, setDue] = useState('');
  const [intervalDays, setIntervalDays] = useState('1');
  const [count, setCount] = useState('1');
  // Pick weekdays (0 = Monday) instead of a day interval. With ∞ on this is a task that
  // repeats weekly on those days; with a count, that many tasks on the next matching days.
  const [byWeekday, setByWeekday] = useState(false);
  const [weekdays, setWeekdays] = useState<number[]>([]);
  const needsWeekdays = mode === 'batch' && byWeekday && weekdays.length === 0;

  const submit = async () => {
    const trimmed = name.trim();
    if (!trimmed || needsWeekdays) return;

    if (mode === 'batch' && recurring) {
      const ok = await act(API.add, {
        list: listName,
        name: trimmed,
        due: due || null,
        ...(byWeekday ? { recurWeekdays: weekdays } : { recurIntervalDays: Number(intervalDays) }),
      });
      if (!ok) return;
    } else if (mode === 'batch') {
      const ok = await act(API.addSeries, {
        list: listName,
        name: trimmed,
        startDue: due || null,
        count: Number(count),
        ...(byWeekday ? { weekdays } : { intervalDays: Number(intervalDays) }),
      });
      if (!ok) return;
    } else {
      await act(API.add, { list: listName, name: trimmed, due: due || null });
    }

    setName('');
    setDue('');
  };

  return (
    <div className={styles.inlineAdd}>
      <button
        type="button"
        className={cx(styles.inlineAddToggle, mode === 'batch' && styles.inlineAddToggleActive)}
        title={mode === 'batch' ? 'Switch to single add' : 'Switch to batch add'}
        onClick={() => setMode(mode === 'batch' ? 'single' : 'batch')}
      >
        <LayersIcon />
      </button>

      <input
        type="text"
        placeholder={MSG.addTask}
        maxLength={MAX_TASK_NAME_LENGTH}
        value={name}
        onChange={e => setName(e.target.value)}
        onKeyDown={e => e.key === 'Enter' && submit()}
      />
      <input type="date" value={due} onChange={e => setDue(e.target.value)} onClick={openDatePicker} />

      <button
        className={cx(styles.inlineAddBtn, needsWeekdays && styles.inlineAddBtnOff)}
        title={needsWeekdays ? 'Pick at least one day' : undefined}
        aria-disabled={needsWeekdays}
        onClick={submit}
      >
        <PlusIcon />
      </button>

      {mode === 'batch' && (
        <div className={styles.inlineAddSeriesRow}>
          <div
            className={styles.inlineAddSeriesGroup}
            title={byWeekday ? 'Days of the week' : 'Days between each task'}
          >
            {/* The ↻ doubles as a toggle: pressed, it becomes a calendar icon and the days-between
                input is swapped for one button per weekday. */}
            <button
              type="button"
              className={cx(
                styles.inlineAddSeriesLabel,
                styles.inlineAddSeriesLead,
                styles.inlineAddSeriesToggle,
                byWeekday && styles.inlineAddToggleActive,
              )}
              title={byWeekday ? 'Switch to days between' : 'Pick days of the week instead'}
              aria-pressed={byWeekday}
              onClick={() => setByWeekday(v => !v)}
            >
              <span className={styles.inlineAddGlyph}>{byWeekday ? <CalendarIcon /> : '↻'}</span>
            </button>
            {byWeekday ? (
              <WeekdayPicker value={weekdays} onChange={setWeekdays} />
            ) : (
              <input
                className={styles.inlineAddNumber}
                type="number"
                min={1}
                aria-label="Days between each task"
                value={intervalDays}
                onChange={e => setIntervalDays(e.target.value)}
              />
            )}
          </div>
          <div
            className={styles.inlineAddSeriesGroup}
            title={recurring ? 'Not used: a recurring task makes one occurrence at a time' : 'Number of tasks to create'}
          >
            {/* The × doubles as the recurring toggle: pressed, it becomes the repeat icon and
                the count is switched off. */}
            <button
              type="button"
              className={cx(
                styles.inlineAddSeriesLabel,
                styles.inlineAddSeriesLead,
                styles.inlineAddSeriesToggle,
                recurring && styles.inlineAddToggleActive,
              )}
              title={recurring ? 'Switch to fixed count' : 'Make this a recurring task instead'}
              aria-pressed={recurring}
              onClick={() => setRecurring(r => !r)}
            >
              <span className={styles.inlineAddGlyph}>{recurring ? <RepeatIcon /> : '×'}</span>
            </button>
            {/* A recurring task has no count: the field stays (still a number input, so it keeps
                its box styling) but is uneditable and shows an en dash placeholder. The typed
                count is kept, so switching back to a fixed count restores it. */}
            <input
              className={styles.inlineAddNumber}
              type="number"
              min={1}
              aria-label="Number of tasks to create"
              value={recurring ? '' : count}
              placeholder={recurring ? '–' : undefined}
              disabled={recurring}
              onChange={e => setCount(e.target.value)}
            />
          </div>
        </div>
      )}
    </div>
  );
};
