import { PlugIcon } from '../icons';
import themeStyles from './ThemeToggle.module.css';

type McpButtonProps = {
  onClick: () => void;
};

const McpButton = ({ onClick }: McpButtonProps) => (
  <button className={themeStyles.themeToggle} title="Connected agents" onClick={onClick}>
    <PlugIcon />
  </button>
);

export { McpButton };
