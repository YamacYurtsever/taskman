import { useCallback, useEffect, useLayoutEffect, useReducer, useRef, useState } from 'react';
import { API, api } from '../../lib/api';
import { clearBreakdownUndo, loadBreakdownUndo, saveBreakdownUndo } from '../../lib/breakdownUndo';
import { setPendingDraft, usePendingDraft } from '../../lib/descriptionDraft';
import { CHECKBOX_LINE } from '../../lib/markdown';
import type { Task, TaskList } from '../../lib/types';
import { cx, formatDue } from '../../lib/utils';
import { BrainIcon, SpinnerIcon, UndoIcon } from '../icons';
import type { Action } from '../tasks/Tasks.shared';
import dueStyles from '../tasks/DueDate.module.css';
import { MarkdownSections } from './MarkdownSections';
import styles from './TaskPanel.module.css';

const FEEDBACK_MS = 700;

type Feedback = 'nothing' | 'error' | null;

type TaskPanelActionsProps = {
  // Whether the server has an AI key. Without one the button stays, disabled, so the header
  // looks the same on every task.
  aiEnabled: boolean;
  task: Task;
  act: Action;
};

// The AI breakdown / revert button. Rendered in the Panel's actions container (next to
// the close button) rather than inside the header, so the two share one aligned row.
const TaskPanelActions = ({ task, aiEnabled, act }: TaskPanelActionsProps) => {
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);
  const [, refreshUndo] = useReducer((n: number) => n + 1, 0);
  const hasPendingEdit = usePendingDraft(task.id);

  // Wordless result feedback: the button briefly shakes (and flashes red on error).
  useEffect(() => {
    if (!feedback) return;
    const timer = setTimeout(() => setFeedback(null), FEEDBACK_MS);
    return () => clearTimeout(timer);
  }, [feedback]);

  // Revert is offered only while the description still equals the AI output.
  const undo = loadBreakdownUndo(task.id);
  const canRevert = !!undo && undo.after === task.description;

  const breakdown = async () => {
    setBusy(true);
    const res = await api.taskBreakdown(task.id);

    if (!res.ok) {
      setFeedback('error');
    } else if (!res.changed) {
      setFeedback('nothing');
    } else {
      saveBreakdownUndo(task.id, { before: task.description, after: res.description });
      const saved = await act(API.taskDescription, { taskId: task.id, description: res.description });
      if (!saved) {
        clearBreakdownUndo(task.id);
        setFeedback('error');
      }
    }

    refreshUndo();
    setBusy(false);
  };

  const revert = async () => {
    if (!undo) return;
    setBusy(true);
    const saved = await act(API.taskDescription, { taskId: task.id, description: undo.before });
    if (saved) clearBreakdownUndo(task.id);
    else setFeedback('error');
    refreshUndo();
    setBusy(false);
  };

  const aiButton = canRevert ? (
    <button
      className={cx(styles.aiBtn, feedback && styles[feedback === 'error' ? 'aiError' : 'aiShake'])}
      title="Revert to original"
      disabled={busy}
      onClick={revert}
    >
      {busy ? <SpinnerIcon size={14} className={styles.spin} /> : <UndoIcon size={14} />}
    </button>
  ) : (
    <button
      className={cx(styles.aiBtn, feedback === 'nothing' && styles.aiShake, feedback === 'error' && styles.aiError)}
      title={
        !aiEnabled
          ? 'AI breakdown is not set up on this server'
          : feedback === 'nothing'
            ? 'Nothing to organize'
            : 'Break down into subtasks (AI)'
      }
      disabled={!aiEnabled || busy || hasPendingEdit || !task.description.trim()}
      onClick={breakdown}
    >
      {busy ? <SpinnerIcon size={14} className={styles.spin} /> : <BrainIcon size={14} />}
    </button>
  );

  return aiButton;
};

// The same button on panels with no task (settings, schedule): dimmed and inert, so every
// panel's header has the same buttons in the same places.
const TaskPanelActionsIdle = () => (
  <button className={styles.aiBtn} title="Open a task to break it down (AI)" disabled>
    <BrainIcon size={14} />
  </button>
);

type TaskPanelHeaderProps = {
  task: Task;
  list: TaskList;
  today: string;
};

const TaskPanelHeader = ({ task, list, today }: TaskPanelHeaderProps) => {
  const dueInfo = task.due ? formatDue(task.due, today) : null;
  const headerRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLSpanElement>(null);
  const titleTextRef = useRef<HTMLSpanElement>(null);
  const dueRef = useRef<HTMLSpanElement>(null);
  const [stacked, setStacked] = useState(false);

  // The title sits on the panel's centerline with the list name to its left and the due date
  // to its right, in side columns of equal width. They all fit on one line only if the title
  // plus twice the wider side (and the two gaps) fits; otherwise the title goes on top and the
  // other two sit together underneath. Fit is judged from the texts' natural widths (not
  // their current boxes), so the answer doesn't depend on the layout being shown and can't
  // flip back and forth.
  const dueLabel = dueInfo?.label;
  useLayoutEffect(() => {
    const header = headerRef.current;
    const title = titleTextRef.current;
    if (!header || !title) return undefined;

    const check = () => {
      const style = getComputedStyle(header);
      const available =
        header.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const gap = parseFloat(style.columnGap) || 0;
      const side = Math.max(listRef.current?.scrollWidth ?? 0, dueRef.current?.scrollWidth ?? 0);
      setStacked(title.offsetWidth + 2 * (side + gap) > available);
    };

    check();
    const observer = new ResizeObserver(check);
    observer.observe(header);
    document.fonts?.ready.then(check);
    return () => observer.disconnect();
  }, [task.name, list.name, dueLabel]);

  return (
    <div
      ref={headerRef}
      className={cx(styles.header, stacked && styles.headerStacked)}
    >
      <span ref={listRef} className={cx(styles.meta, styles.listName)}>{list.name}</span>
      <h2 className={styles.taskName}>
        <span ref={titleTextRef}>{task.name}</span>
      </h2>
      <div className={styles.headerRight}>
        {dueInfo && (
          <span ref={dueRef} className={cx(styles.meta, dueInfo.cls && dueStyles[dueInfo.cls])}>
            {dueInfo.label}
          </span>
        )}
      </div>
    </div>
  );
};

type TaskPanelBodyProps = {
  task: Task;
  act: Action;
};

const TaskPanelBody = ({ task, act }: TaskPanelBodyProps) => {
  const [prevTaskId, setPrevTaskId] = useState(task.id);
  const [isEditing, setIsEditing] = useState(false);
  const [localDesc, setLocalDesc] = useState(task.description);
  const [prevServerDesc, setPrevServerDesc] = useState(task.description);
  const hasPendingEdit = usePendingDraft(task.id);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const taskIdRef = useRef(task.id);

  useEffect(() => {
    taskIdRef.current = task.id;
  });

  if (prevTaskId !== task.id) {
    setPrevTaskId(task.id);
    setLocalDesc(task.description);
    setIsEditing(false);
  }

  // Adopt descriptions changed from outside this panel (e.g. AI breakdown or
  // revert) — but never clobber text the user is typing or hasn't saved yet.
  if (prevServerDesc !== task.description) {
    setPrevServerDesc(task.description);
    if (!isEditing && !hasPendingEdit && task.description !== localDesc) {
      setLocalDesc(task.description);
    }
  }

  useEffect(() => {
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
      setPendingDraft(null);
    };
  }, []);

  const scheduleSave = useCallback((value: string) => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      act(API.taskDescription, {
        taskId: taskIdRef.current,
        description: value,
      }).finally(() => {
        if (!timerRef.current) setPendingDraft(null);
      });
    }, 600);
  }, [act]);

  const handleChange = (value: string) => {
    setLocalDesc(value);
    setPendingDraft(task.id);
    scheduleSave(value);
  };

  const toggleCheckbox = useCallback((lineIdx: number) => {
    setLocalDesc(prev => {
      const lines = prev.split('\n');
      const match = lines[lineIdx]?.match(CHECKBOX_LINE);
      if (!match) return prev;
      const [, indent, mark, rest] = match;
      lines[lineIdx] = `${indent}- [${mark.toLowerCase() === 'x' ? ' ' : 'x'}] ${rest}`;
      const newDesc = lines.join('\n');
      if (timerRef.current) clearTimeout(timerRef.current);
      setPendingDraft(null);
      act(API.taskDescription, { taskId: taskIdRef.current, description: newDesc });
      return newDesc;
    });
  }, [act]);

  return (
    <div className={styles.descriptionArea}>
      {isEditing ? (
        <textarea
          autoFocus
          className={styles.textarea}
          value={localDesc}
          onChange={e => handleChange(e.target.value)}
          onBlur={() => setIsEditing(false)}
          placeholder="Add a description..."
        />
      ) : localDesc ? (
        <MarkdownSections
          text={localDesc}
          contentClassName={styles.descView}
          contentProps={{ onClick: () => setIsEditing(true) }}
          linkClassName={styles.link}
          checkboxLineClassName={styles.checkboxLine}
          onToggleCheckbox={toggleCheckbox}
        />
      ) : (
        <div
          className={cx(styles.descView, styles.descPlaceholder)}
          onClick={() => setIsEditing(true)}
        >
          Add a description...
        </div>
      )}
    </div>
  );
};

export { TaskPanelActions, TaskPanelActionsIdle, TaskPanelHeader, TaskPanelBody };
