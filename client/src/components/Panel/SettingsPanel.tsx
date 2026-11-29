import { AppearanceButton } from '../Topbar/AppearanceButton';
import { InfoButton } from '../Topbar/InfoButton';
import { McpButton } from '../Topbar/McpButton';
import { SoundToggle } from '../Topbar/SoundToggle';
import themeStyles from '../Topbar/ThemeToggle.module.css';
import { SignOutIcon } from '../icons';
import { AppearancePanelBody } from './AppearancePanel';
import type { DueColors } from './AppearancePanel';
import { InfoPanelBody } from './InfoPanel';
import { McpPanelBody } from './McpPanel';
import styles from './SettingsPanel.module.css';

type SettingsView = 'info' | 'agents' | 'appearance';

type SettingsPanelHeaderProps = {
  view: SettingsView | null;
  onSelectView: (view: SettingsView | null) => void;
  onLogout: () => void;
};

// Views (info, agents, appearance) show their content below and toggle on click; the rest are
// actions that act in place. All share one row that wraps centered when it doesn't fit.
const SettingsPanelHeader = ({
  view,
  onSelectView,
  onLogout,
}: SettingsPanelHeaderProps) => {
  const toggle = (next: SettingsView) => onSelectView(view === next ? null : next);

  return (
    <div className={styles.header}>
      <div className={styles.capsule}>
        <InfoButton active={view === 'info'} onClick={() => toggle('info')} />
        <McpButton active={view === 'agents'} onClick={() => toggle('agents')} />
        <AppearanceButton active={view === 'appearance'} onClick={() => toggle('appearance')} />
        <SoundToggle />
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

type SettingsPanelBodyProps = {
  view: SettingsView | null;
  colors: DueColors;
  onAccentChange: (color: string | null) => void;
  onPastChange: (color: string | null) => void;
  onTodayChange: (color: string | null) => void;
};

const SettingsPanelBody = ({ view, ...appearance }: SettingsPanelBodyProps) => {
  if (view === 'info') return <InfoPanelBody />;
  if (view === 'agents') return <McpPanelBody />;
  if (view === 'appearance') return <AppearancePanelBody {...appearance} />;
  return null;
};

export type { SettingsView };
export { SettingsPanelHeader, SettingsPanelBody };
