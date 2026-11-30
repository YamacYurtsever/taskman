import { cx } from '../../lib/utils';
import { SettingsIcon } from '../icons';
import themeStyles from './ThemeToggle.module.css';

type SettingsButtonProps = {
  open: boolean;
  onClick: () => void;
};

const SettingsButton = ({ open, onClick }: SettingsButtonProps) => (
  <button
    className={cx(themeStyles.themeToggle, themeStyles.outlineHover, open && themeStyles.active)}
    title="Settings"
    aria-pressed={open}
    onClick={onClick}
  >
    {/* Larger than the other icons; the stroke is lowered to keep the same rendered weight
        (1.8px at 18px on the 24-unit grid). */}
    <SettingsIcon className={themeStyles.iconLarge} strokeWidth={2.4} />
  </button>
);

export { SettingsButton };
