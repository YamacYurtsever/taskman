import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import {
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from 'react-router-dom';

import styles from './App.module.css';
import { AnalyticsPanelBody, AnalyticsPanelHeader } from './components/Panel/AnalyticsPanel';
import { DayCalendarPanelBody, DayCalendarPanelHeader } from './components/Panel/DayCalendarPanel';
import { Panel } from './components/Panel/Panel';
import type { PanelSize } from './components/Panel/Panel';
import { SettingsPanelBody, SettingsPanelHeader } from './components/Panel/SettingsPanel';
import type { SettingsView } from './components/Panel/SettingsPanel';
import { SelectedTaskContext } from './lib/selectedTask';
import { TaskPanelActions, TaskPanelActionsIdle, TaskPanelBody, TaskPanelHeader } from './components/Panel/TaskPanel';
import { Sidebar } from './components/Sidebar/Sidebar';
import { Topbar } from './components/Topbar/Topbar';
import { useAppData } from './hooks/useAppData';
import { useIsMobile } from './hooks/useIsMobile';
import { useIsNarrow } from './hooks/useIsNarrow';
import { api, setUnauthorizedHandler } from './lib/api';
import { canGoBack, canGoForward, goBack, pushEntry, takeForward } from './lib/panelHistory';
import { applyAccent, applyDueColors } from './lib/theme';
import type { StateResponse, Task, TaskFilter } from './lib/types';
import { cx, MSG } from './lib/utils';
import { CalendarView } from './views/CalendarView';
import { CardsView } from './views/CardsView';
import { DaysheetView } from './views/DaysheetView';
import { FocusedView } from './views/FocusedView';
import { LoginView } from './views/LoginView';

type Action = (path: string, body: unknown) => Promise<boolean>;

const PANEL_SIZE_KEY = 'panelSize';
// Least width the page keeps beside the open panel. Tasks fit in one card column; the
// calendar and daysheet need more to stay usable.
const WIDE_PAGE_MIN_CONTENT_W = 480;
// Matches --animation-d-lg, the duration of Panel's slide-out CSS animation.
const PANEL_EXIT_MS = 320;

const loadStoredPanelSize = (): PanelSize => {
  const raw = localStorage.getItem(PANEL_SIZE_KEY);
  if (!raw) return null;
  if (raw === 'full') return 'full';
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
};

// One thing the side panel can show. The panel keeps a stack of these (see lib/panelHistory)
// so Back can return to the previous content; the last entry is what's showing.
type PanelEntry =
  | { type: 'task'; taskId: string }
  | { type: 'settings'; view: SettingsView | null }
  | { type: 'day-calendar'; date: string }
  | { type: 'analytics' };

const entriesEqual = (a: PanelEntry, b: PanelEntry) => {
  if (a.type !== b.type) return false;
  if (a.type === 'task' && b.type === 'task') return a.taskId === b.taskId;
  if (a.type === 'settings' && b.type === 'settings') return a.view === b.view;
  if (a.type === 'day-calendar' && b.type === 'day-calendar') return a.date === b.date;
  return true;
};

type RouteProps = {
  data: StateResponse;
  filter: TaskFilter;
  act: Action;
  openDetail: (task: Task) => void;
};

type RequireDataProps = {
  loading: boolean;
  data: StateResponse | null;
  children: (data: StateResponse) => ReactNode;
};

const RequireData = ({ loading, data, children }: RequireDataProps) => {
  if (loading) return <p>Loading...</p>;
  if (!data) return <div className="empty">{MSG.noTasks}</div>;
  return children(data);
};

const TasksRoute = ({ data, filter, act, openDetail }: RouteProps) => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  return (
    <CardsView
      data={data}
      filter={filter}
      selectedGroup={searchParams.get('group')}
      selectGroup={id => navigate(id ? `/tasks?group=${id}` : '/tasks')}
      selectList={id => navigate(`/list/${id}`)}
      act={act}
      openDetail={openDetail}
    />
  );
};

const ListRoute = ({ data, filter, act, openDetail }: RouteProps) => {
  const { listId } = useParams<{ listId: string }>();

  if (!listId) {
    return <Navigate to="/tasks" replace />;
  }

  return <FocusedView data={data} listId={listId} filter={filter} act={act} openDetail={openDetail} />;
};

type AuthenticatedAppProps = {
  onLogout: () => void;
};

const AuthenticatedApp = ({ onLogout }: AuthenticatedAppProps) => {
  const [filter, setFilter] = useState<TaskFilter>('all');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [panelStack, setPanelStack] = useState<PanelEntry[]>([]);
  // Entries Back stepped over (nearest last); any new opening discards them.
  const [forwardStack, setForwardStack] = useState<PanelEntry[]>([]);
  const [lastSidePanel, setLastSidePanel] = useState<PanelEntry | null>(null);
  const [panelMounted, setPanelMounted] = useState(false);
  const [panelClosing, setPanelClosing] = useState(false);
  const [panelSize, setPanelSize] = useState<PanelSize>(loadStoredPanelSize);
  const panelCloseTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wasPanelOpenRef = useRef(false);
  const {
    data,
    calendarUrl,
    accentColor,
    setAccentColor,
    pastColor,
    todayColor,
    setDueColor,
    aiEnabled,
    loading,
    act,
    refresh,
    logout,
    reconnectCalendar,
  } = useAppData();
  const isMobile = useIsMobile();
  const isNarrow = useIsNarrow();

  // Applied here (always mounted) rather than in the settings controls.
  useEffect(() => {
    applyAccent(accentColor);
  }, [accentColor]);

  useEffect(() => {
    applyDueColors({ past: pastColor, today: todayColor });
  }, [pastColor, todayColor]);

  const handlePanelResize = useCallback((size: PanelSize) => {
    setPanelSize(size);
    if (size === null) {
      localStorage.removeItem(PANEL_SIZE_KEY);
    } else {
      localStorage.setItem(PANEL_SIZE_KEY, String(size));
    }
  }, []);

  useEffect(() => {
    if (isNarrow) handlePanelResize(null);
  }, [isNarrow, handlePanelResize]);

  const handleLogout = useCallback(async () => {
    await logout();
    onLogout();
  }, [logout, onLogout]);

  const sidePanel = panelStack[panelStack.length - 1] ?? null;
  const currentTask = sidePanel?.type === 'task' && data
    ? (data.tasks.find(t => t.id === sidePanel.taskId) ?? null)
    : null;
  const currentTaskList = currentTask
    ? (data!.lists.find(l => l.id === currentTask.listId) ?? null)
    : null;
  const showingSettingsNow = sidePanel?.type === 'settings';
  const showingDayCalendarNow = sidePanel?.type === 'day-calendar';
  const showingAnalyticsNow = sidePanel?.type === 'analytics';
  // Whether the panel should be open right now — driven straight off sidePanel,
  // used only to decide the animation direction (see the effect below).
  const targetOpen = showingSettingsNow || showingDayCalendarNow || showingAnalyticsNow || !!(currentTask && currentTaskList);

  // History is cleared whenever the panel closes — including when the shown task vanishes
  // (deleted, or replaced by its next occurrence) — so every opening starts fresh.
  useEffect(() => {
    if (data && panelStack.length > 0 && !targetOpen) setPanelStack([]);
    if (panelStack.length === 0) setForwardStack(f => (f.length > 0 ? [] : f));
  }, [data, panelStack, targetOpen]);

  // The panel keeps rendering its last content while it fades out, since sidePanel
  // itself goes back to null immediately on close (before the exit animation ends).
  useEffect(() => {
    if (targetOpen) setLastSidePanel(sidePanel);
  }, [targetOpen, sidePanel]);

  useEffect(() => {
    const wasOpen = wasPanelOpenRef.current;
    wasPanelOpenRef.current = targetOpen;

    if (targetOpen) {
      if (panelCloseTimerRef.current) clearTimeout(panelCloseTimerRef.current);
      setPanelClosing(false);
      setPanelMounted(true);
      return;
    }

    if (wasOpen) {
      setPanelClosing(true);
      panelCloseTimerRef.current = setTimeout(() => {
        setPanelMounted(false);
        setPanelClosing(false);
      }, PANEL_EXIT_MS);
    }
  }, [targetOpen]);

  useEffect(() => {
    return () => {
      if (panelCloseTimerRef.current) clearTimeout(panelCloseTimerRef.current);
    };
  }, []);

  const displayedTask = lastSidePanel?.type === 'task' && data
    ? (data.tasks.find(t => t.id === lastSidePanel.taskId) ?? null)
    : null;
  const displayedTaskList = displayedTask
    ? (data!.lists.find(l => l.id === displayedTask.listId) ?? null)
    : null;
  const showingSettings = lastSidePanel?.type === 'settings';
  const displayedSettingsView = lastSidePanel?.type === 'settings' ? lastSidePanel.view : null;
  const displayedDayCalendarDate = lastSidePanel?.type === 'day-calendar' ? lastSidePanel.date : null;
  const showingDayCalendar = !!displayedDayCalendarDate;
  const showingAnalytics = lastSidePanel?.type === 'analytics';

  const pushPanel = useCallback(
    (entry: PanelEntry) => {
      setForwardStack([]);
      setPanelStack(stack => pushEntry(stack, entry, entriesEqual));
    },
    [],
  );
  // Clicking the already-open task closes the panel, like the gear and the analytics button.
  const openDetail = useCallback(
    (task: Task) => {
      setForwardStack([]);
      setPanelStack(stack => {
        const top = stack[stack.length - 1];
        return top?.type === 'task' && top.taskId === task.id
          ? []
          : pushEntry(stack, { type: 'task', taskId: task.id }, entriesEqual);
      });
    },
    [],
  );
  // The gear closes settings when it's already showing; otherwise it opens it (a new step).
  const toggleSettings = useCallback(
    () => {
      setForwardStack([]);
      setPanelStack(stack =>
        stack[stack.length - 1]?.type === 'settings'
          ? []
          : pushEntry(stack, { type: 'settings', view: null }, entriesEqual),
      );
    },
    [],
  );
  // Each settings view switch is its own history step.
  const selectSettingsView = useCallback(
    (view: SettingsView | null) => pushPanel({ type: 'settings', view }),
    [pushPanel],
  );
  const openDayCalendar = useCallback((date: string) => pushPanel({ type: 'day-calendar', date }), [pushPanel]);
  // Clicking the analytics button closes the panel when it's already showing, like the gear does for settings.
  const toggleAnalytics = useCallback(
    () => {
      setForwardStack([]);
      setPanelStack(stack =>
        stack[stack.length - 1]?.type === 'analytics'
          ? []
          : pushEntry(stack, { type: 'analytics' }, entriesEqual),
      );
    },
    [],
  );
  const closeDetail = useCallback(() => setPanelStack([]), []);

  // An entry is only worth going back to while what it shows still exists.
  const isEntryValid = useCallback(
    (entry: PanelEntry) => entry.type !== 'task' || !!data?.tasks.some(t => t.id === entry.taskId),
    [data],
  );
  const goBackInPanel = useCallback(() => {
    const top = panelStack[panelStack.length - 1];
    if (top) setForwardStack(f => [...f, top].slice(-20));
    setPanelStack(goBack(panelStack, isEntryValid));
  }, [panelStack, isEntryValid]);
  const goForwardInPanel = useCallback(() => {
    const taken = takeForward(forwardStack, isEntryValid);
    if (!taken) return;
    setForwardStack(taken.rest);
    setPanelStack(pushEntry(panelStack, taken.entry, entriesEqual));
  }, [forwardStack, panelStack, isEntryValid]);
  const backAvailable = canGoBack(panelStack, isEntryValid);
  const forwardAvailable = canGoForward(forwardStack, isEntryValid);

  // Route changes should reset the panel outright, not play its slide-out
  // animation over whatever view we just navigated to.
  const closeDetailImmediate = useCallback(() => {
    if (panelCloseTimerRef.current) clearTimeout(panelCloseTimerRef.current);
    wasPanelOpenRef.current = false;
    setPanelStack([]);
    setLastSidePanel(null);
    setPanelClosing(false);
    setPanelMounted(false);
  }, []);

  const location = useLocation();
  const { pathname } = location;
  const showingCalendar = pathname === '/calendar' && calendarUrl;
  const activeCalendarUrl = isMobile
    ? calendarUrl.replace('mode=WEEK', 'mode=AGENDA')
    : calendarUrl;

  useEffect(() => {
    if (!isMobile) {
      setSidebarOpen(false);
    }
  }, [isMobile]);

  // Where the panel covers the page (narrow layout) it closes on every route change; on
  // desktop it stays open across pages, except that a full-width panel (which hides the
  // page) drops back to its default width so the new page shows. Refs, so resizing the
  // window or the panel doesn't count as a route change.
  const isNarrowRef = useRef(isNarrow);
  const panelSizeRef = useRef(panelSize);
  useEffect(() => {
    isNarrowRef.current = isNarrow;
    panelSizeRef.current = panelSize;
  }, [isNarrow, panelSize]);

  useEffect(() => {
    setSidebarOpen(false);
    if (isNarrowRef.current) closeDetailImmediate();
    else if (panelSizeRef.current === 'full') handlePanelResize(null);
  }, [location, closeDetailImmediate, handlePanelResize]);

  return (
    <SelectedTaskContext.Provider value={currentTask?.id ?? null}>
      <Sidebar
        data={data}
        filter={filter}
        act={act}
        refresh={refresh}
        isMobile={isMobile}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />
      {isMobile && sidebarOpen && (
        <button
          aria-label="Close navigation"
          className={styles.sidebarBackdrop}
          onClick={() => setSidebarOpen(false)}
        />
      )}
      <div className={styles.content}>

        <Topbar
          filter={filter}
          setFilter={setFilter}
          showMenuButton={isMobile}
          onMenuClick={() => setSidebarOpen(true)}
          settingsOpen={showingSettingsNow}
          onSettingsClick={toggleSettings}
          onOpenDayCalendar={openDayCalendar}
          openDayDate={sidePanel?.type === 'day-calendar' ? sidePanel.date : null}
        />
        <main className={cx(styles.main, panelMounted && styles.mainWithPanel)}>

          <div
            className={cx(
              styles.routeContent,
              panelMounted && (isNarrow || panelSize === 'full') && styles.routeContentHidden,
            )}
            hidden={false}
          >
            <div className={styles.routeInner} hidden={!!showingCalendar}>
              <Routes>
                <Route path="/" element={<Navigate to="/tasks" replace />} />
                <Route
                  path="/calendar"
                  element={<CalendarView calendarUrl={calendarUrl} onConnect={reconnectCalendar} />}
                />
                <Route
                  path="/daysheet"
                  element={
                    <DaysheetView
                      data={data}
                      act={act}
                      refresh={refresh}
                      onToggleAnalytics={toggleAnalytics}
                      analyticsActive={showingAnalyticsNow}
                    />
                  }
                />
                <Route
                  path="/tasks"
                  element={
                    <RequireData loading={loading} data={data}>
                      {data => <TasksRoute data={data} filter={filter} act={act} openDetail={openDetail} />}
                    </RequireData>
                  }
                />
                <Route
                  path="/list/:listId"
                  element={
                    <RequireData loading={loading} data={data}>
                      {data => <ListRoute data={data} filter={filter} act={act} openDetail={openDetail} />}
                    </RequireData>
                  }
                />
              </Routes>
            </div>

            {calendarUrl && (
              <iframe
                hidden={!showingCalendar}
                className={styles.calendarFrame}
                src={activeCalendarUrl}
                title="Calendar"
              />
            )}
          </div>

          {panelMounted && (
            <Panel
              closing={panelClosing}
              onClose={closeDetail}
              panelSize={panelSize}
              onResize={handlePanelResize}
              resizable={!isNarrow}
              onBack={backAvailable ? goBackInPanel : undefined}
              onForward={forwardAvailable ? goForwardInPanel : undefined}
              showHistory
              minContentWidth={pathname === '/calendar' || pathname === '/daysheet' ? WIDE_PAGE_MIN_CONTENT_W : undefined}
              header={
                showingSettings
                  ? (
                      <SettingsPanelHeader view={displayedSettingsView} />
                    )
                  : showingDayCalendar
                    ? <DayCalendarPanelHeader />
                    : showingAnalytics
                      ? <AnalyticsPanelHeader />
                      : (displayedTask && displayedTaskList && (
                          <TaskPanelHeader
                            key={displayedTask.id}
                            task={displayedTask}
                            list={displayedTaskList}
                            today={data!.today}
                          />
                        ))
              }
              headerActions={
                !showingSettings && !showingDayCalendar && !showingAnalytics && displayedTask
                  ? <TaskPanelActions key={displayedTask.id} task={displayedTask} aiEnabled={aiEnabled} act={act} />
                  : <TaskPanelActionsIdle />
              }
            >
              {showingSettings
                ? (
                    <SettingsPanelBody
                      view={displayedSettingsView}
                      onSelectView={selectSettingsView}
                      onLogout={handleLogout}
                      colors={{ accent: accentColor, past: pastColor, today: todayColor }}
                      onAccentChange={setAccentColor}
                      onPastChange={color => setDueColor('past', color)}
                      onTodayChange={color => setDueColor('today', color)}
                    />
                  )
                : showingDayCalendar
                  ? <DayCalendarPanelBody calendarUrl={calendarUrl} date={displayedDayCalendarDate!} />
                  : showingAnalytics
                    ? <AnalyticsPanelBody />
                    : (displayedTask && <TaskPanelBody task={displayedTask} act={act} />)}
            </Panel>
          )}
        </main>
      </div>
    </SelectedTaskContext.Provider>
  );
};

const App = () => {
  const [authenticated, setAuthenticated] = useState<boolean | null>(null);

  useEffect(() => {
    setUnauthorizedHandler(() => setAuthenticated(false));
    api.authStatus().then(res => {
      setAuthenticated(res?.authenticated ?? false);
    });
  }, []);

  if (authenticated === null) return null;
  if (!authenticated) return (
    <Routes>
      <Route path="/login" element={<LoginView />} />
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
  return <AuthenticatedApp onLogout={() => setAuthenticated(false)} />;
};

export type { Action };
export { App };
