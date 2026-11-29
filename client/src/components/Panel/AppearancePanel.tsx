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

// Wordless: the light/dark toggle, then three color swatches (future = the app accent,
// today, past). Tooltips name each one.
const AppearancePanelBody = ({ colors, onAccentChange, onPastChange, onTodayChange }: AppearancePanelBodyProps) => (
  <div className={styles.content}>
    <div className={styles.row}>
      <ThemeToggle />
      <ColorSwatch color={colors.accent} cssVar="--accent" title="Future and accent color" onChange={onAccentChange} />
      <ColorSwatch color={colors.today} cssVar="--due-today" title="Today color" onChange={onTodayChange} />
      <ColorSwatch color={colors.past} cssVar="--due-past" title="Past due color" onChange={onPastChange} />
    </div>
  </div>
);

export type { DueColors };
export { AppearancePanelBody };
