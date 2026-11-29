import { PlugIcon } from '../icons';
import { cx } from '../../lib/utils';
import themeStyles from './ThemeToggle.module.css';

type McpButtonProps = {
  onClick: () => void;
  active?: boolean;
};

const McpButton = ({ onClick, active = false }: McpButtonProps) => (
  <button
    className={cx(themeStyles.themeToggle, active && themeStyles.active)}
    title="Connected Agents"
    aria-pressed={active}
    onClick={onClick}
  >
    <PlugIcon />
  </button>
);

export { McpButton };
