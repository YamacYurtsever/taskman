import { useSyncExternalStore } from 'react';

// Theme and accent are applied by the app shell (not by their settings controls),
// so they take effect at startup even while the settings panel is closed.
type Theme = 'light' | 'dark';

const THEME_KEY = 'theme';
const DARK_QUERY = '(prefers-color-scheme: dark)';

// The user's explicit choice, or null if they have never toggled the theme.
const getStoredTheme = (): Theme | null => {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    return stored === 'dark' || stored === 'light' ? stored : null;
  } catch {
    return null;
  }
};

const getSystemTheme = (): Theme =>
  window.matchMedia?.(DARK_QUERY).matches ? 'dark' : 'light';

// An explicit choice wins; otherwise follow the browser/OS.
const resolveTheme = (): Theme => getStoredTheme() ?? getSystemTheme();

// The current theme as a tiny external store, so anything showing it (the toggle's icon,
// the "Dark Mode"/"Light Mode" label) stays in sync without prop drilling.
let currentTheme: Theme = resolveTheme();
const themeListeners = new Set<() => void>();

const subscribeToTheme = (listener: () => void) => {
  themeListeners.add(listener);
  return () => {
    themeListeners.delete(listener);
  };
};

const useTheme = (): Theme => useSyncExternalStore(subscribeToTheme, () => currentTheme);

// Shows a theme without recording it as the user's choice.
const applyTheme = (theme: Theme) => {
  currentTheme = theme;
  themeListeners.forEach(listener => listener());
  document.documentElement.setAttribute('data-theme', theme);
};

// The user picked a theme: show it and remember it (from then on the browser setting is
// ignored).
const setTheme = (theme: Theme) => {
  applyTheme(theme);
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // storage unavailable: the choice just won't persist
  }
};

// Called once before the first render. Until the user has chosen, the app also follows
// live changes to the browser/OS color scheme. (Not recording the initial value is what
// keeps "nothing recorded" meaning "use the browser default".)
const initTheme = () => {
  applyTheme(resolveTheme());
  window.matchMedia?.(DARK_QUERY).addEventListener('change', () => {
    if (!getStoredTheme()) applyTheme(getSystemTheme());
  });
};

const applyAccent = (color: string | null) => {
  const root = document.documentElement;
  if (color) {
    root.style.setProperty('--accent', color);
    root.style.setProperty('--accent-bg', `${color}1a`);
  } else {
    root.style.removeProperty('--accent');
    root.style.removeProperty('--accent-bg');
  }
};

// Due-date color overrides; null restores the default from style.css.
const applyDueColors = (colors: { past: string | null; today: string | null }) => {
  const root = document.documentElement;
  for (const [name, color] of [['past', colors.past], ['today', colors.today]] as const) {
    if (color) {
      root.style.setProperty(`--due-${name}`, color);
      root.style.setProperty(`--due-${name}-bg`, `${color}1a`);
    } else {
      root.style.removeProperty(`--due-${name}`);
      root.style.removeProperty(`--due-${name}-bg`);
    }
  }
};

// Resolves any CSS color (including oklch() defaults) to #rrggbb, which is what
// <input type="color"> needs as its starting value.
const cssColorToHex = (value: string): string => {
  const ctx = document.createElement('canvas').getContext('2d');
  if (!ctx) return '#000000';
  ctx.fillStyle = '#000000';
  ctx.fillStyle = value.trim();
  ctx.fillRect(0, 0, 1, 1);
  const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
  return `#${[r, g, b].map(n => n.toString(16).padStart(2, '0')).join('')}`;
};

export type { Theme };
export { applyAccent, applyDueColors, cssColorToHex, initTheme, setTheme, useTheme };
