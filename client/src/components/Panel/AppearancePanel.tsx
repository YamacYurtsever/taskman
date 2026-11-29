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

// One row per setting, like Connected Agents: the name on the left (each color's name is
// drawn in that color, with the task rows' own due classes) and its control on the right.
// Future is the app accent. Tooltips repeat the control's purpose.
const AppearancePanelBody = ({ colors, onAccentChange, onPastChange, onTodayChange }: AppearancePanelBodyProps) => (
  <div className={styles.content}>
    <div className={styles.row}>
      <span className={styles.name}>Dark mode</span>
      <ThemeToggle />
    </div>
    <div className={styles.row}>
      <span className={cx(styles.name, dueStyles['due-upcoming'])}>Future tasks</span>
      <ColorSwatch color={colors.accent} cssVar="--accent" title="Future and accent color" onChange={onAccentChange} />
    </div>
    <div className={styles.row}>
      <span className={cx(styles.name, dueStyles['due-today'])}>Today tasks</span>
      <ColorSwatch color={colors.today} cssVar="--due-today" title="Today color" onChange={onTodayChange} />
    </div>
    <div className={styles.row}>
      <span className={cx(styles.name, dueStyles['due-overdue'])}>Past tasks</span>
      <ColorSwatch color={colors.past} cssVar="--due-past" title="Past due color" onChange={onPastChange} />
    </div>
  </div>
);

export type { DueColors };
export { AppearancePanelBody };
