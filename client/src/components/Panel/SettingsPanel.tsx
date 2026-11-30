import { AppearanceButton } from '../Topbar/AppearanceButton';
import { InfoButton } from '../Topbar/InfoButton';
import { McpButton } from '../Topbar/McpButton';
import { ExportButton } from '../Topbar/ExportButton';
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
  view: SettingsView;
  onSelectView: (view: SettingsView) => void;
  onLogout: () => void;
};

// Views (info, agents, appearance) show their content below when pressed (pressing the one
// already showing does nothing); the rest are actions that act in place. All share one row
// that wraps centered when it doesn't fit.
const SettingsPanelHeader = ({
  view,
  onSelectView,
  onLogout,
}: SettingsPanelHeaderProps) => {
  const select = onSelectView;

  return (
    <div className={styles.header}>
      <div className={styles.capsule}>
        <InfoButton active={view === 'info'} onClick={() => select('info')} />
        <McpButton active={view === 'agents'} onClick={() => select('agents')} />
        <AppearanceButton active={view === 'appearance'} onClick={() => select('appearance')} />
        <SoundToggle />
        <ExportButton />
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
  view: SettingsView;
  colors: DueColors;
  onAccentChange: (color: string | null) => void;
  onPastChange: (color: string | null) => void;
  onTodayChange: (color: string | null) => void;
};

const SettingsPanelBody = ({ view, ...appearance }: SettingsPanelBodyProps) => {
  if (view === 'info') return <InfoPanelBody />;
  if (view === 'agents') return <McpPanelBody />;
  return <AppearancePanelBody {...appearance} />;
};

export type { SettingsView };
export { SettingsPanelHeader, SettingsPanelBody };
