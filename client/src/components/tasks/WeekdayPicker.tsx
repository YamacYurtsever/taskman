import { WEEKDAY_NAMES, cx } from '../../lib/utils';
import styles from './Tasks.module.css';

type WeekdayPickerProps = {
  // Selected weekdays, 0 (Monday) to 6 (Sunday).
  value: number[];
  onChange: (days: number[]) => void;
  // Smaller buttons, for the inline edit row.
  compact?: boolean;
};

// Seven toggles, Monday first. A switched-on day stays accent blue.
const WeekdayPicker = ({ value, onChange, compact = false }: WeekdayPickerProps) => (
  <div className={cx(styles.weekdays, compact && styles.weekdaysCompact)}>
    {WEEKDAY_NAMES.map((name, day) => {
      const on = value.includes(day);
      return (
        <button
          key={name}
          type="button"
          className={cx(styles.weekday, on && styles.weekdayOn)}
          title={name}
          aria-pressed={on}
          onClick={() => onChange(on ? value.filter(d => d !== day) : [...value, day].sort())}
        >
          {name[0]}
        </button>
      );
    })}
  </div>
);

export { WeekdayPicker };
