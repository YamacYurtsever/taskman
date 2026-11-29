// Single-level undo for AI breakdown, kept per task in this browser only.
// Revert is offered while the description still equals `after` exactly.
type BreakdownUndo = { before: string; after: string };

const key = (taskId: string) => `taskman.breakdownUndo.${taskId}`;

const loadBreakdownUndo = (taskId: string): BreakdownUndo | null => {
  try {
    const raw = localStorage.getItem(key(taskId));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (typeof parsed?.before === 'string' && typeof parsed?.after === 'string') return parsed;
  } catch {
    // storage unavailable or corrupt: behave as if there is no undo
  }
  return null;
};

const saveBreakdownUndo = (taskId: string, undo: BreakdownUndo) => {
  try {
    localStorage.setItem(key(taskId), JSON.stringify(undo));
  } catch {
    // no undo if storage is unavailable
  }
};

const clearBreakdownUndo = (taskId: string) => {
  try {
    localStorage.removeItem(key(taskId));
  } catch {
    // ignore
  }
};

export type { BreakdownUndo };
export { loadBreakdownUndo, saveBreakdownUndo, clearBreakdownUndo };
