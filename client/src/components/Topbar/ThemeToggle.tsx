import { MoonIcon, SunIcon } from '../icons';
import { setTheme, useTheme } from '../../lib/theme';
import styles from './ThemeToggle.module.css';

const ThemeToggle = () => {
  const theme = useTheme();

  return (
    <button
      className={styles.themeToggle}
      title="Toggle theme"
      onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
    >
      {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
    </button>
  );
};

export { ThemeToggle };
