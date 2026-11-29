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

// One row per setting, like Connected Agents: the control on the left, and for each color
// a live sample (a real due label, drawn with the same classes the task rows use) on the
// right. Future is the app accent. Tooltips name the controls.
const AppearancePanelBody = ({ colors, onAccentChange, onPastChange, onTodayChange }: AppearancePanelBodyProps) => (
  <div className={styles.content}>
    <div className={styles.row}>
      <ThemeToggle />
    </div>
    <div className={styles.row}>
      <ColorSwatch color={colors.accent} cssVar="--accent" title="Future and accent color" onChange={onAccentChange} />
      <span className={cx(styles.sample, dueStyles['due-upcoming'])}>Tomorrow</span>
    </div>
    <div className={styles.row}>
      <ColorSwatch color={colors.today} cssVar="--due-today" title="Today color" onChange={onTodayChange} />
      <span className={cx(styles.sample, dueStyles['due-today'])}>Today</span>
    </div>
    <div className={styles.row}>
      <ColorSwatch color={colors.past} cssVar="--due-past" title="Past due color" onChange={onPastChange} />
      <span className={cx(styles.sample, dueStyles['due-overdue'])}>Yesterday</span>
    </div>
  </div>
);

export type { DueColors };
export { AppearancePanelBody };
