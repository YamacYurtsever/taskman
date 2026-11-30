import { useLayoutEffect, useRef, useState } from 'react';
import type { CSSProperties } from 'react';
import { cx } from '../../lib/utils';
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
  // The view showing below the buttons; null is the blank panel settings opens on.
  view: SettingsView | null;
  onSelectView: (view: SettingsView | null) => void;
  onLogout: () => void;
};

// Views (info, agents, appearance) toggle: pressing one shows its content below, pressing it
// again goes back to the blank panel. The rest are actions that act in place. All share one
// bar: one line when the buttons fit the space they have, otherwise even rows (see below).
const SettingsPanelHeader = ({
  view,
  onSelectView,
  onLogout,
}: SettingsPanelHeaderProps) => {
  const toggle = (next: SettingsView) => onSelectView(view === next ? null : next);
  const headerRef = useRef<HTMLDivElement>(null);
  const capsuleRef = useRef<HTMLDivElement>(null);
  // How many columns to wrap into when the buttons don't fit on one line (null = one line).
  const [columns, setColumns] = useState<number | null>(null);

  // Measured, not hardcoded: it counts how many buttons fit across the width the header
  // really has, and if they all do the bar stays on one line. Otherwise it spreads them over
  // the fewest rows that fit and shares them evenly (six buttons, room for five: two rows
  // of three, not five and one), so no row is left with an empty cell. Adding or removing a
  // button needs no change here.
  useLayoutEffect(() => {
    const header = headerRef.current;
    const capsule = capsuleRef.current;
    if (!header || !capsule) return undefined;

    const fit = () => {
      const headerStyle = getComputedStyle(header);
      const available =
        header.clientWidth - parseFloat(headerStyle.paddingLeft) - parseFloat(headerStyle.paddingRight);
      const cell = parseFloat(getComputedStyle(capsule).getPropertyValue('--theme-w'));
      const frame = capsule.offsetWidth - capsule.clientWidth;
      const count = capsule.children.length;
      const perRow = Math.max(1, Math.floor((available - frame) / cell));

      setColumns(perRow >= count ? null : Math.ceil(count / Math.ceil(count / perRow)));
    };

    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(header);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={headerRef} className={styles.header}>
      <div
        ref={capsuleRef}
        className={cx(styles.capsule, columns !== null && styles.capsuleWrapped)}
        style={columns !== null ? ({ '--capsule-cols': columns } as CSSProperties) : undefined}
      >
        <InfoButton active={view === 'info'} onClick={() => toggle('info')} />
        <McpButton active={view === 'agents'} onClick={() => toggle('agents')} />
        <AppearanceButton active={view === 'appearance'} onClick={() => toggle('appearance')} />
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
