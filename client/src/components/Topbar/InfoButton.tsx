import { InfoIcon } from '../icons';
import { cx } from '../../lib/utils';
import themeStyles from './ThemeToggle.module.css';

type InfoButtonProps = {
  onClick: () => void;
  active?: boolean;
};

const InfoButton = ({ onClick, active = false }: InfoButtonProps) => (
  <button
    className={cx(themeStyles.themeToggle, active && themeStyles.active)}
    title="Information"
    aria-pressed={active}
    onClick={onClick}
  >
    <InfoIcon />
  </button>
);

export { InfoButton };
