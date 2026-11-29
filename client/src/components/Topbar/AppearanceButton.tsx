import { PaintbrushIcon } from '../icons';
import { cx } from '../../lib/utils';
import themeStyles from './ThemeToggle.module.css';

type AppearanceButtonProps = {
  onClick: () => void;
  active?: boolean;
};

const AppearanceButton = ({ onClick, active = false }: AppearanceButtonProps) => (
  <button
    className={cx(themeStyles.themeToggle, active && themeStyles.active)}
    title="Appearance"
    aria-pressed={active}
    onClick={onClick}
  >
    <PaintbrushIcon />
  </button>
);

export { AppearanceButton };
