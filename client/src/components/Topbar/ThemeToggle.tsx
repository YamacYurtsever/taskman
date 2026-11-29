import { useState } from 'react';
import { applyTheme, getStoredTheme } from '../../lib/theme';
import type { Theme } from '../../lib/theme';
import styles from './ThemeToggle.module.css';

const ThemeToggle = () => {
  const [theme, setTheme] = useState<Theme>(getStoredTheme);

  const toggle = () => {
    const next: Theme = theme === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    setTheme(next);
  };

  return (
    <button
      className={styles.themeToggle}
      title="Toggle theme"
      onClick={toggle}
    >
      {theme === 'dark' ? '☀' : '☾'}
    </button>
  );
};

export { ThemeToggle };
