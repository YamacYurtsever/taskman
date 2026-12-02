import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AnalyticsIcon,
  CheckIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  DeleteIcon,
  EditIcon,
  PlusIcon,
} from '../components/icons';
import { API, api } from '../lib/api';
import type { DaysheetEntry, DaysheetResponse, PinnedSection, StateResponse } from '../lib/types';
import { cx, MAX_LOG_TEXT_LENGTH, MSG, localDateStr, sortByName, todayStr } from '../lib/utils';
import styles from './DaysheetView.module.css';

type Action = (path: string, body: unknown) => Promise<boolean>;

type DaysheetViewProps = {
  data: StateResponse | null;
  act: Action;
  refresh: () => Promise<void>;
  onToggleAnalytics: () => void;
  analyticsActive: boolean;
};

type TimelineProps = {
  entries: DaysheetEntry[];
  pinnedSections: PinnedSection[];
  act: Action;
  refresh: () => Promise<void>;
};

type TimelineEntryProps = {
  entry: DaysheetEntry;
  inGroup: boolean;
  act: Action;
  refresh: () => Promise<void>;
};

type LogFormProps = {
  date: string;
  lists: StateResponse['lists'];
  act: Action;
};

const DaysheetView = ({ data, act, refresh, onToggleAnalytics, analyticsActive }: DaysheetViewProps) => {
  const [date, setDate] = useState(data?.today ?? todayStr());
  const [daysheet, setDaysheet] = useState<DaysheetResponse | null>(null);
  const dateInputRef = useRef<HTMLInputElement>(null);
  const autoTodayRef = useRef(date);

  const fetchDaysheet = useCallback(async (date: string) => {
    setDaysheet(await api.daysheet(date));
  }, []);

  useEffect(() => {
    fetchDaysheet(date);
  }, [date, fetchDaysheet]);

  useEffect(() => {
    if (data?.today && data.today !== autoTodayRef.current) {
      setDate(current => (current === autoTodayRef.current ? data.today! : current));
      autoTodayRef.current = data.today;
    }
  }, [data?.today]);

  const localAct = useCallback(
    async (path: string, body: unknown) => {
      const ok = await act(path, body);
      await fetchDaysheet(date);
      return ok;
    },
    [act, fetchDaysheet, date],
  );

  const localRefresh = useCallback(async () => {
    await Promise.all([refresh(), fetchDaysheet(date)]);
  }, [refresh, fetchDaysheet, date]);

  const shiftDay = (delta: number) => {
    const next = parseLocalDate(date);
    next.setDate(next.getDate() + delta);
    setDate(dateString(next));
  };

  const openDatePicker = () => {
    const input = dateInputRef.current;
    if (!input) return;

    const pickerInput = input as HTMLInputElement & { showPicker?: () => void };
    if (pickerInput.showPicker) {
      pickerInput.showPicker();
      return;
    }

    input.focus();
    input.click();
  };

  const entries = daysheet?.entries ?? [];
  const pinnedSections = daysheet?.pinnedSections ?? [];
  const lists = data?.lists ?? [];

  return (
    <div className={styles.daysheetView}>
      <div className={styles.daysheetHeader}>
        <h1 className={styles.daysheetTitle}>{MSG.daysheet}</h1>

        <div className={styles.headerRight}>
          <div className={styles.dateNav}>
            <button className={styles.dateNavBtn} onClick={() => shiftDay(-1)}>
              <ChevronLeftIcon />
            </button>

            <button className={styles.dateNavLabel} onClick={openDatePicker}>
              {dateLabel(date)}
            </button>

            <input
              ref={dateInputRef}
              className={styles.dateNavPicker}
              type="date"
              value={date}
              onChange={e => setDate(e.target.value)}
              tabIndex={-1}
              aria-hidden="true"
            />

            <button className={styles.dateNavBtn} onClick={() => shiftDay(1)}>
              <ChevronRightIcon />
            </button>
          </div>

          <button
            className={cx(styles.analyticsBtn, analyticsActive && styles.analyticsBtnActive)}
            title="Analytics"
            onClick={onToggleAnalytics}
          >
            <AnalyticsIcon />
          </button>
        </div>
      </div>

      <Timeline entries={entries} pinnedSections={pinnedSections} act={localAct} refresh={localRefresh} />

      {lists.length > 0 && <LogForm date={date} lists={lists} act={localAct} />}
    </div>
  );
};

const Timeline = ({ entries, pinnedSections, act, refresh }: TimelineProps) => {
  const sections = groupEntries(entries, pinnedSections);

  if (!sections.length) {
    return (
      <div className={styles.timeline}>
        <div className="empty">{MSG.noEntries}</div>
      </div>
    );
  }

  return (
    <div className={styles.timeline}>
      {sections.map(section => (
        <div key={section.id} className={styles.timelineGroup}>
          <div className={styles.timelineGroupName}>{section.name}</div>

          {section.items.map(entry => (
            <TimelineEntry
              key={entry.id}
              entry={entry}
              inGroup={section.inGroup}
              act={act}
              refresh={refresh}
            />
          ))}
        </div>
      ))}
    </div>
  );
};

const TimelineEntry = ({ entry, inGroup, act, refresh }: TimelineEntryProps) => {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(entry.text);

  const save = async () => {
    const newText = text.trim();
    if (!newText) return;

    await act(API.daysheetEdit, { id: entry.id, text: newText });
    setEditing(false);
  };

  if (editing) {
    return (
      <div className={`${styles.timelineEntry} ${styles.timelineEditRow}`}>
        {/* The same text box as a plain entry, so the leading dot stays while editing. */}
        <span className={styles.timelineText}>
          <input
            autoFocus
            autoComplete="off"
            className={styles.timelineEditInput}
            maxLength={MAX_LOG_TEXT_LENGTH}
            value={text}
            onChange={e => setText(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter') save();
              if (e.key === 'Escape') refresh();
            }}
          />
        </span>

        <div className={styles.timelineActions}>
          <button className={`action-btn sav ${styles.timelineAction}`} title="Save" onClick={save}>
            <CheckIcon />
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.timelineEntry}>
      <span className={styles.timelineText}>
        {entryText(entry)}
        {inGroup && <span className={styles.timelineListTag}>{entry.listName}</span>}
      </span>

      <div className={styles.timelineActions}>
        {entry.type === 'log' && (
          <button
            className={`action-btn edt ${styles.timelineAction}`}
            title="Edit"
            onClick={() => setEditing(true)}
          >
            <EditIcon />
          </button>
        )}

        <button
          className={`action-btn del ${styles.timelineAction}`}
          title="Delete"
          onClick={() => act(API.daysheetDelete, { id: entry.id })}
        >
          <DeleteIcon />
        </button>
      </div>
    </div>
  );
};

const LogForm = ({ date, lists, act }: LogFormProps) => {
  const sorted = sortByName(lists);
  const [listName, setListName] = useState(sorted[0]?.name ?? '');
  const [text, setText] = useState('');

  const submit = () => {
    const trimmed = text.trim();
    if (!trimmed) return;

    act(API.log, { list: listName, text: trimmed, date });
    setText('');
  };

  return (
    <div className={styles.logForm}>
      <div className={styles.logFormSelect}>
        <div className={styles.logFormSelectInner}>
          <select value={listName} onChange={e => setListName(e.target.value)}>
            {sorted.map(list => (
              <option key={list.id} value={list.name}>
                {list.name}
              </option>
            ))}
          </select>
          <ChevronDownIcon className={styles.logFormSelectArrow} strokeWidth={1.3} />
        </div>
      </div>

      <input
        type="text"
        autoComplete="off"
        placeholder={MSG.entryText}
        maxLength={MAX_LOG_TEXT_LENGTH}
        value={text}
        onChange={e => setText(e.target.value)}
        onKeyDown={e => e.key === 'Enter' && submit()}
      />

      <button className={styles.logFormBtn} onClick={submit}>
        <PlusIcon />
      </button>
    </div>
  );
};

const dateString = localDateStr;

const parseLocalDate = (date: string) =>
  new Date(`${date}T12:00:00`);

const dateLabel = (date: string) => {
  const today = todayStr();
  if (date === today) return MSG.today;

  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  if (date === dateString(yesterday)) return MSG.yesterday;

  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  if (date === dateString(tomorrow)) return MSG.tomorrow;

  return parseLocalDate(date).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
  });
};

// First word of a done task's name -> its past-tense conjugation, so "Talk to John"
// reads as "Talked to John" instead of the generic "Finished Talk to John".
const DONE_VERB_MAP: Record<string, string> = {
  talk: 'Talked',
  go: 'Went',
  cook: 'Cooked',
};

const doneEntryText = (text: string) => {
  const spaceIdx = text.indexOf(' ');
  const firstWord = spaceIdx === -1 ? text : text.slice(0, spaceIdx);
  const rest = spaceIdx === -1 ? '' : text.slice(spaceIdx);
  const conjugated = DONE_VERB_MAP[firstWord.toLowerCase()];
  return conjugated ? `${conjugated}${rest}` : `Finished ${text}`;
};

const entryText = (entry: Pick<DaysheetEntry, 'type' | 'text'>) => {
  if (entry.type === 'done') return doneEntryText(entry.text);
  if (entry.type === 'continue') return `Continued ${entry.text}`;
  return entry.text;
};

const groupEntries = (entries: DaysheetEntry[], pinnedSections: PinnedSection[]) => {
  const sections = new Map<
    string,
    { id: string; name: string; inGroup: boolean; items: DaysheetEntry[] }
  >();

  for (const entry of entries) {
    if (!sections.has(entry.sectionId)) {
      sections.set(entry.sectionId, {
        id: entry.sectionId,
        name: entry.sectionName,
        inGroup: entry.inGroup,
        items: [],
      });
    }

    sections.get(entry.sectionId)?.items.push(entry);
  }

  for (const ps of pinnedSections) {
    if (!sections.has(ps.sectionId)) {
      sections.set(ps.sectionId, {
        id: ps.sectionId,
        name: ps.sectionName,
        inGroup: ps.inGroup,
        items: [],
      });
    }
  }

  return sortByName([...sections.values()]);
};

export { DaysheetView };
