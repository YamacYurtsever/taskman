import { useSyncExternalStore } from 'react';

// Which task (if any) has a description edit typed but not yet saved. The
// panel header reads this so AI breakdown never runs on stale server text.
let pendingTaskId: string | null = null;
const listeners = new Set<() => void>();

const setPendingDraft = (taskId: string | null) => {
  if (pendingTaskId === taskId) return;
  pendingTaskId = taskId;
  listeners.forEach(l => l());
};

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};

const usePendingDraft = (taskId: string) =>
  useSyncExternalStore(subscribe, () => pendingTaskId === taskId);

export { setPendingDraft, usePendingDraft };
