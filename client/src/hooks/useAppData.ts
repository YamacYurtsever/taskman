import { useCallback, useEffect, useState } from 'react';
import { API, api } from '../lib/api';
import { playContinueSound, playDoneSound } from '../lib/sound';
import type { StateResponse } from '../lib/types';


export const useAppData = () => {
  const [data, setData] = useState<StateResponse | null>(null);
  const [calendarUrl, setCalendarUrl] = useState('');
  const [calendarAuthValid, setCalendarAuthValid] = useState(true);
  const [accentColor, setAccentColorState] = useState<string | null>(null);
  const [pastColor, setPastColor] = useState<string | null>(null);
  const [todayColor, setTodayColor] = useState<string | null>(null);
  const [aiEnabled, setAiEnabled] = useState(false);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setData(await api.state());
  }, []);

  const act = useCallback(async (path: string, body: unknown) => {
    const res = await api.post(path, body);

    if (res?.ok) {
      if (path === API.done) playDoneSound();
      if (path === API.continue) playContinueSound();
      setData(await api.state());
      return true;
    }

    return false;
  }, []);

  useEffect(() => {
    const syncConfig = async () => {
      try {
        const browserTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
        let config = await api.config();

        if (config && browserTimezone && browserTimezone !== config.calendarTimezone) {
          const res = await api.setTimezone(browserTimezone);
          if (res?.ok) {
            config = await api.config();
          }
        }

        setCalendarUrl(config?.calendarUrl || '');
        setCalendarAuthValid(config?.calendarAuthValid ?? true);
        setAccentColorState(config?.accentColor ?? null);
        setPastColor(config?.pastColor ?? null);
        setTodayColor(config?.todayColor ?? null);
        setAiEnabled(config?.aiEnabled ?? false);
        setData(await api.state());
      } finally {
        setLoading(false);
      }
    };

    syncConfig();
  }, []);

  const setAccentColor = useCallback(async (color: string | null) => {
    setAccentColorState(color);
    await api.setAccentColor(color);
  }, []);

  const setDueColor = useCallback(async (which: 'past' | 'today', color: string | null) => {
    (which === 'past' ? setPastColor : setTodayColor)(color);
    await api.setDueColor(which, color);
  }, []);

  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === 'visible') {
        refresh();
      }
    };

    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, [refresh]);

  const logout = useCallback(async () => {
    await api.logout();
  }, []);

  const reconnectCalendar = useCallback(async () => {
    const res = await api.oauthStart();
    if (res?.url) {
      window.location.href = res.url;
    }
  }, []);

  return {
    data,
    calendarUrl,
    calendarAuthValid,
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
  };
};
