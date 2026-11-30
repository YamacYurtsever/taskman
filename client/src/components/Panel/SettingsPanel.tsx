import { useState } from 'react';
import type { ReactNode } from 'react';
import { isMuted, setMuted } from '../../lib/sound';
import {
  ChevronRightIcon,
  DownloadIcon,
  InfoIcon,
  PaintbrushIcon,
  PlugIcon,
  SignOutIcon,
  SoundOffIcon,
  SoundOnIcon,
} from '../icons';
import { AppearancePanelBody } from './AppearancePanel';
import type { DueColors } from './AppearancePanel';
import { InfoPanelBody } from './InfoPanel';
import { McpPanelBody } from './McpPanel';
import styles from './SettingsPanel.module.css';

type SettingsView = 'info' | 'agents' | 'appearance';

const VIEW_TITLES: Record<SettingsView, string> = {
  info: 'Information',
  agents: 'Connected Agents',
  appearance: 'Appearance',
};

type SettingsPanelHeaderProps = {
  // The page showing below: null is the settings list itself.
  view: SettingsView | null;
};

// Settings is a list of labelled options. Choosing a view (Information, Connected Agents,
// Appearance) opens it as its own page in the panel, and the panel's Back button returns to
// the list; the quick actions (sound, download, sign out) act in place. The header is just the
// page's title, centered on the panel like the schedule's.
const SettingsPanelHeader = ({ view }: SettingsPanelHeaderProps) => (
  <h2 className={styles.title}>{view ? VIEW_TITLES[view] : 'Settings'}</h2>
);

type MenuRowProps = {
  icon: ReactNode;
  label: string;
  // What sits at the right: a chevron for a view, a state ("On"), or nothing for an action.
  trailing?: ReactNode;
  onClick: () => void;
};

const MenuRow = ({ icon, label, trailing, onClick }: MenuRowProps) => (
  <button type="button" className={styles.menuRow} onClick={onClick}>
    <span className={styles.menuIcon}>{icon}</span>
    <span className={styles.menuLabel}>{label}</span>
    {trailing && <span className={styles.menuTrailing}>{trailing}</span>}
  </button>
);

type SettingsMenuProps = {
  onSelectView: (view: SettingsView) => void;
  onLogout: () => void;
};

// Three bordered groups, each with hairlines between its rows (the look the icon bar had):
// views, then quick actions, then sign out, so a view is never mistaken for an action.
const SettingsMenu = ({ onSelectView, onLogout }: SettingsMenuProps) => {
  const [muted, setMutedState] = useState(isMuted);
  const chevron = <ChevronRightIcon size={14} />;

  return (
    <div className={styles.menu}>
      <div className={styles.menuGroup}>
        <MenuRow icon={<InfoIcon />} label="Information" trailing={chevron} onClick={() => onSelectView('info')} />
        <MenuRow icon={<PlugIcon />} label="Connected Agents" trailing={chevron} onClick={() => onSelectView('agents')} />
        <MenuRow
          icon={<PaintbrushIcon />}
          label="Appearance"
          trailing={chevron}
          onClick={() => onSelectView('appearance')}
        />
      </div>

      <div className={styles.menuGroup}>
        <MenuRow
          icon={muted ? <SoundOffIcon /> : <SoundOnIcon />}
          label="Sound"
          trailing={muted ? 'Off' : 'On'}
          onClick={() => {
            setMuted(!muted);
            setMutedState(!muted);
          }}
        />
        <MenuRow
          icon={<DownloadIcon />}
          label="Download your data"
          onClick={() => window.location.assign('/api/export')}
        />
      </div>

      <div className={styles.menuGroup}>
        <MenuRow
          icon={<SignOutIcon />}
          label="Sign out"
          onClick={() => {
            if (confirm('Sign out?')) onLogout();
          }}
        />
      </div>
    </div>
  );
};

type SettingsPanelBodyProps = {
  view: SettingsView | null;
  onSelectView: (view: SettingsView) => void;
  onLogout: () => void;
  colors: DueColors;
  onAccentChange: (color: string | null) => void;
  onPastChange: (color: string | null) => void;
  onTodayChange: (color: string | null) => void;
};

const SettingsPanelBody = ({ view, onSelectView, onLogout, ...appearance }: SettingsPanelBodyProps) => {
  if (view === 'info') return <InfoPanelBody />;
  if (view === 'agents') return <McpPanelBody />;
  if (view === 'appearance') return <AppearancePanelBody {...appearance} />;
  return <SettingsMenu onSelectView={onSelectView} onLogout={onLogout} />;
};

export type { SettingsView };
export { SettingsPanelHeader, SettingsPanelBody };
