import { cx } from '../../lib/utils';
import themeStyles from './ThemeToggle.module.css';
import styles from './SettingsButton.module.css';

type SettingsButtonProps = {
  open: boolean;
  onClick: () => void;
};

const SettingsButton = ({ open, onClick }: SettingsButtonProps) => (
  <button
    className={cx(themeStyles.themeToggle, open && themeStyles.active)}
    title="Settings"
    aria-pressed={open}
    onClick={onClick}
  >
    <span className={styles.gearIcon} />
  </button>
);

export { SettingsButton };
