import { AccentPicker } from '../Topbar/AccentPicker';
import { InfoButton } from '../Topbar/InfoButton';
import { McpButton } from '../Topbar/McpButton';
import { SoundToggle } from '../Topbar/SoundToggle';
import { ThemeToggle } from '../Topbar/ThemeToggle';
import themeStyles from '../Topbar/ThemeToggle.module.css';
import { SignOutIcon } from '../icons';
import { InfoPanelBody } from './InfoPanel';
import { McpPanelBody } from './McpPanel';
import styles from './SettingsPanel.module.css';

type SettingsView = 'info' | 'agents';

type SettingsPanelHeaderProps = {
  view: SettingsView | null;
  onSelectView: (view: SettingsView | null) => void;
  accentColor: string | null;
  onAccentColorChange: (color: string | null) => void;
  onLogout: () => void;
};

// Views (info, agents) show their content below and toggle on click; the rest are
// actions that act in place. All share one row that wraps centered when it doesn't fit.
const SettingsPanelHeader = ({
  view,
  onSelectView,
  accentColor,
  onAccentColorChange,
  onLogout,
}: SettingsPanelHeaderProps) => {
  const toggle = (next: SettingsView) => onSelectView(view === next ? null : next);

  return (
    <div className={styles.header}>
      <div className={styles.capsule}>
        <InfoButton active={view === 'info'} onClick={() => toggle('info')} />
        <McpButton active={view === 'agents'} onClick={() => toggle('agents')} />
        <SoundToggle />
        <ThemeToggle />
        <AccentPicker accentColor={accentColor} onChange={onAccentColorChange} />
        <button
          className={themeStyles.themeToggle}
          title="Sign out"
          onClick={() => {
            if (confirm('Sign out?')) onLogout();
          }}
        >
          <SignOutIcon />
        </button>
      </div>
    </div>
  );
};

const SettingsPanelBody = ({ view }: { view: SettingsView | null }) => {
  if (view === 'info') return <InfoPanelBody />;
  if (view === 'agents') return <McpPanelBody />;
  return null;
};

export type { SettingsView };
export { SettingsPanelHeader, SettingsPanelBody };
