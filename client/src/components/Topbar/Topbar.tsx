import { useLocation } from 'react-router-dom';
import type { CSSProperties } from 'react';
import type { TaskFilter } from '../../lib/types';
import { MenuIcon } from '../icons';
import { NextEventPill } from './NextEventPill';
import { SettingsButton } from './SettingsButton';
import styles from './Topbar.module.css';

type TopbarProps = {
  filter: TaskFilter;
  setFilter: (filter: TaskFilter) => void;
  showMenuButton: boolean;
  onMenuClick: () => void;
  settingsOpen: boolean;
  onSettingsClick: () => void;
  onOpenDayCalendar?: (date: string) => void;
  // Date of the day schedule currently open in the side panel, if any.
  openDayDate?: string | null;
};

const filters: TaskFilter[] = ['all', 'week', 'day'];

const label = (f: TaskFilter) =>
  f[0].toUpperCase() + f.slice(1);

const Topbar = ({
  filter,
  setFilter,
  showMenuButton,
  onMenuClick,
  settingsOpen,
  onSettingsClick,
  onOpenDayCalendar,
  openDayDate = null,
}: TopbarProps) => {
  const { pathname } = useLocation();
  const activeIndex = filters.indexOf(filter);

  const showFilter =
    pathname === '/tasks' || pathname.startsWith('/list/');

  return (
    <div className={styles.topbar}>
      <div className={styles.leftControls}>
        {showMenuButton && (
          <button className={styles.menuBtn} title="Open navigation" onClick={onMenuClick}>
            <MenuIcon size={14} />
          </button>
        )}
        <NextEventPill onOpenDay={onOpenDayCalendar} openDayDate={openDayDate} />
      </div>

      {showFilter && (
        <div
          className={styles.filterPills}
          style={{ '--active-index': activeIndex } as CSSProperties}
        >
          <div className={styles.filterIndicator} aria-hidden="true" />
          {filters.map(f => (
            <button
              key={f}
              className={styles.filterPill}
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
            >
              {label(f)}
            </button>
          ))}
        </div>
      )}

      <SettingsButton open={settingsOpen} onClick={onSettingsClick} />
    </div>
  );
};

export { Topbar };
