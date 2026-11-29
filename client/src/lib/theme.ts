// Theme and accent are applied by the app shell (not by their settings controls),
// so they take effect at startup even while the settings panel is closed.
type Theme = 'light' | 'dark';

const THEME_KEY = 'theme';

const getStoredTheme = (): Theme => {
  try {
    return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light';
  } catch {
    return 'light';
  }
};

const applyTheme = (theme: Theme) => {
  document.documentElement.setAttribute('data-theme', theme);
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // storage unavailable: the theme just won't persist
  }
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
export { applyAccent, applyDueColors, applyTheme, cssColorToHex, getStoredTheme };
