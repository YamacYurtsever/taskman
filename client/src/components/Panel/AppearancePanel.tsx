import { useTheme } from '../../lib/theme';
import { cx } from '../../lib/utils';
import dueStyles from '../tasks/DueDate.module.css';
import { ColorSwatch } from '../Topbar/ColorSwatch';
import { ThemeToggle } from '../Topbar/ThemeToggle';
import styles from './AppearancePanel.module.css';

type DueColors = {
  accent: string | null;
  past: string | null;
  today: string | null;
};

type AppearancePanelBodyProps = {
  colors: DueColors;
  onAccentChange: (color: string | null) => void;
  onPastChange: (color: string | null) => void;
  onTodayChange: (color: string | null) => void;
};

// One row per setting, like Connected Agents: the control on the left and its name beside it
// (each color's name is drawn in that color, with the task rows' own due classes).
// Future is the app accent. Tooltips repeat the control's purpose.
const AppearancePanelBody = ({ colors, onAccentChange, onPastChange, onTodayChange }: AppearancePanelBodyProps) => {
  // The label names what the toggle will switch to.
  const theme = useTheme();

  return (
    <div className={styles.content}>
      <div className={styles.group}>
        <div className={styles.row}>
          <ThemeToggle />
          <span className={styles.name}>{theme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>
        </div>
        <div className={styles.row}>
          <ColorSwatch color={colors.accent} cssVar="--accent" title="Future and accent color" onChange={onAccentChange} />
          <span className={cx(styles.name, dueStyles['due-upcoming'])}>Future Tasks</span>
        </div>
        <div className={styles.row}>
          <ColorSwatch color={colors.today} cssVar="--due-today" title="Today color" onChange={onTodayChange} />
          <span className={cx(styles.name, dueStyles['due-today'])}>Today's Tasks</span>
        </div>
        <div className={styles.row}>
          <ColorSwatch color={colors.past} cssVar="--due-past" title="Past due color" onChange={onPastChange} />
          <span className={cx(styles.name, dueStyles['due-overdue'])}>Past Tasks</span>
        </div>
      </div>
    </div>
  );
};

export type { DueColors };
export { AppearancePanelBody };
