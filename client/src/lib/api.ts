import type {
  ApiResult,
  AuthStatusResponse,
  BreakdownResponse,
  ConfigResponse,
  DaysheetResponse,
  McpConnection,
  NextEventResponse,
  StateResponse,
} from './types';

const API = {
  authStatus: '/api/auth/status',
  oauthStart: '/api/oauth/start',
  logout: '/api/logout',

  config: '/api/config',
  configTimezone: '/api/config/timezone',
  configAccentColor: '/api/config/accent-color',
  configDueColor: '/api/config/due-color',
  state: '/api/state',
  daysheet: '/api/daysheet',
  nextEvent: '/api/next-event',
  mcpConnections: '/api/mcp/connections',
  mcpRevoke: '/api/mcp/revoke',

  add: '/api/add',
  addSeries: '/api/add-series',
  addList: '/api/add-list',
  addGroup: '/api/add-group',
  duplicate: '/api/duplicate',
  moveTask: '/api/move-task',
  moveList: '/api/move-list',
  renameList: '/api/rename-list',
  deleteList: '/api/delete-list',
  renameGroup: '/api/rename-group',
  deleteGroup: '/api/delete-group',

  done: '/api/done',
  undo: '/api/undo',
  skipTask: '/api/skip-task',
  delete: '/api/delete',
  continue: '/api/continue',
  edit: '/api/edit',
  log: '/api/log',

  daysheetDelete: '/api/daysheet/delete',
  daysheetEdit: '/api/daysheet/edit',
  taskDescription: '/api/task-description',
  pinList: '/api/pin-list',
  flagTask: '/api/flag-task',
  taskBreakdown: '/api/task-breakdown',
} as const;

let unauthorizedHandler: (() => void) | null = null;

const setUnauthorizedHandler = (handler: () => void) => {
  unauthorizedHandler = handler;
};

const request = async <T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T | null> => {
  const opts: RequestInit = { method };

  if (body !== undefined) {
    opts.headers = { 'Content-Type': 'application/json' };
    opts.body = JSON.stringify(body);
  }

  try {
    const res = await fetch(path, opts);
    const json = await res.json().catch(() => null);

    if (res.status === 401) {
      unauthorizedHandler?.();
      return null;
    }

    if (!res.ok) {
      console.log(json?.message || json?.error || 'Request failed');
      return null;
    }

    return json as T;
  } catch {
    console.log('Request failed');
    return null;
  }
};

// Unlike `request`, surfaces the server's error message so the UI can show it.
const taskBreakdown = async (taskId: string): Promise<BreakdownResponse> => {
  const failure = (message: string): BreakdownResponse => ({ ok: false, message, description: '', changed: false });
  try {
    const res = await fetch(API.taskBreakdown, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ taskId }),
    });
    if (res.status === 401) {
      unauthorizedHandler?.();
      return failure('Signed out');
    }
    const json = await res.json().catch(() => null);
    return json ?? failure('Request failed');
  } catch {
    return failure('Request failed');
  }
};

const api = {
  authStatus: () => request<AuthStatusResponse>('GET', API.authStatus),
  oauthStart: () => request<{ url: string }>('GET', API.oauthStart),
  logout: () => request<ApiResult>('POST', API.logout),

  config: () => request<ConfigResponse>('GET', API.config),
  setTimezone: (timezone: string) => request<ApiResult>('POST', API.configTimezone, { timezone }),
  setAccentColor: (accentColor: string | null) =>
    request<ApiResult>('POST', API.configAccentColor, { accentColor }),
  setDueColor: (which: 'past' | 'today', color: string | null) =>
    request<ApiResult>('POST', API.configDueColor, { which, color }),
  state: () => request<StateResponse>('GET', API.state),
  daysheet: (date: string) =>
    request<DaysheetResponse>('GET', `${API.daysheet}?date=${encodeURIComponent(date)}`),
  nextEvent: () => request<NextEventResponse>('GET', API.nextEvent),
  mcpConnections: () => request<{ connections: McpConnection[] }>('GET', API.mcpConnections),
  mcpRevoke: (id: string) => request<ApiResult>('POST', API.mcpRevoke, { id }),
  taskBreakdown,
  post: (path: string, body: unknown) => request<ApiResult>('POST', path, body),
};

export {
  API,
  request,
  api,
  setUnauthorizedHandler,
};
