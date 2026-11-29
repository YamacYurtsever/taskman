// Pure helpers for the side panel's history stack (the last entry is what's showing).
const MAX_PANEL_HISTORY = 20;

// Opening something pushes it, except re-opening what's already on top (a no-op, so
// clicking the same task twice doesn't create a back step). The oldest entries drop off
// once the stack is full.
const pushEntry = <T,>(stack: T[], entry: T, equal: (a: T, b: T) => boolean): T[] => {
  const top = stack[stack.length - 1];
  if (top !== undefined && equal(top, entry)) return stack;
  return [...stack, entry].slice(-MAX_PANEL_HISTORY);
};

// Pops the top entry, then keeps popping past entries that are no longer valid (a task
// that was deleted, or replaced by its next occurrence under a new id).
const goBack = <T,>(stack: T[], isValid: (entry: T) => boolean): T[] => {
  const next = stack.slice(0, -1);
  while (next.length > 0 && !isValid(next[next.length - 1])) next.pop();
  return next;
};

// Whether Back would land on something: at least one valid entry below the top.
const canGoBack = <T,>(stack: T[], isValid: (entry: T) => boolean): boolean =>
  stack.slice(0, -1).some(isValid);

export { canGoBack, goBack, pushEntry };
