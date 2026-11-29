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

export type { Theme };
export { applyAccent, applyTheme, getStoredTheme };
