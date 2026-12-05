import { useCallback, useEffect, useState } from 'react';
import {
  api,
  type AppStateResponse,
  type DeviceState,
  type LogEntry,
  type TaskInfo,
} from '@/api/client';
import { DataDirCard } from '@/components/DataDirCard';
import { Shell, type NavTab } from '@/components/Shell';
import { DashboardPage } from '@/pages/DashboardPage';
import { FlashPage } from '@/pages/FlashPage';
import { PackagePage } from '@/pages/PackagePage';
import { RootPage } from '@/pages/RootPage';
import { SafetyPage } from '@/pages/SafetyPage';
import { ToolsPage } from '@/pages/ToolsPage';

const EMPTY_DEVICE: DeviceState = {
  present: false,
  mode: '',
  serial: '',
  model: '',
  codename: '',
  slot: '',
  build_id: '',
  android_version: '',
  locked: '',
};

const FONT_SCALE_KEY = 'lrom.ui.fontScale';
const THEME_KEY = 'lrom.ui.theme';
const DEFAULT_FONT_SCALE = 1.1;

function loadInitialTheme(): 'dark' | 'light' {
  try {
    const raw = window.localStorage.getItem(THEME_KEY);
    if (raw === 'light' || raw === 'dark') return raw;
  } catch {
    // ignore storage errors
  }
  return 'dark';
}

function loadInitialFontScale(): number {
  try {
    const raw = window.localStorage.getItem(FONT_SCALE_KEY);
    if (raw) {
      const val = Number(raw);
      if (Number.isFinite(val) && val >= 0.85 && val <= 1.5) return val;
    }
  } catch {
    // ignore storage errors
  }
  return DEFAULT_FONT_SCALE;
}

export function App() {
  const [tab, setTab] = useState<NavTab>('dashboard');
  const [theme, setTheme] = useState<'dark' | 'light'>(loadInitialTheme);
  const [fontScale, setFontScale] = useState<number>(loadInitialFontScale);
  const [state, setState] = useState<AppStateResponse | null>(null);
  const [device, setDevice] = useState<DeviceState>(EMPTY_DEVICE);
  const [activeTask, setActiveTask] = useState<TaskInfo | null>(null);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const [savingDataDir, setSavingDataDir] = useState(false);
  const [toast, setToast] = useState<{ text: string; level: string } | null>(null);

  const updateFontScale = useCallback((next: number) => {
    const clamped = Math.round(Math.min(1.5, Math.max(0.85, next)) * 20) / 20;
    setFontScale(clamped);
    try {
      window.localStorage.setItem(FONT_SCALE_KEY, String(clamped));
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem(THEME_KEY, theme);
    } catch {
      // ignore
    }
  }, [theme]);

  useEffect(() => {
    document.documentElement.style.fontSize = `${(16 * fontScale).toFixed(2)}px`;
  }, [fontScale]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!e.ctrlKey && !e.metaKey) return;
      if (e.key === '=' || e.key === '+') {
        e.preventDefault();
        setFontScale((prev) => {
          const next = Math.round(Math.min(1.5, prev + 0.1) * 20) / 20;
          try {
            window.localStorage.setItem(FONT_SCALE_KEY, String(next));
          } catch {
            // ignore
          }
          return next;
        });
      } else if (e.key === '-') {
        e.preventDefault();
        setFontScale((prev) => {
          const next = Math.round(Math.max(0.85, prev - 0.1) * 20) / 20;
          try {
            window.localStorage.setItem(FONT_SCALE_KEY, String(next));
          } catch {
            // ignore
          }
          return next;
        });
      } else if (e.key === '0') {
        e.preventDefault();
        updateFontScale(DEFAULT_FONT_SCALE);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [updateFontScale]);

  const notify = useCallback((text: string, level: 'info' | 'ok' | 'warn' | 'error' = 'info') => {
    setToast({ text, level });
    setLogs((prev) => [...prev.slice(-400), { ts: Date.now() / 1000, level, text }]);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 4000);
    return () => window.clearTimeout(t);
  }, [toast]);

  const loadState = useCallback(async () => {
    try {
      const data = await api.getState();
      setState(data);
      setDevice(data.device);
      setActiveTask(data.active_task);
      if (data.active_task?.logs) {
        setLogs(data.active_task.logs);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : '连接本地后端失败', 'error');
    }
  }, [notify]);

  useEffect(() => {
    void loadState();
    const unsub = api.subscribeEvents((ev) => {
      if (ev.type === 'state' && ev.state) {
        const st = ev.state as AppStateResponse;
        setState(st);
        setDevice(st.device);
        setActiveTask(st.active_task);
      } else if (ev.type === 'device' && ev.device) {
        setDevice(ev.device as DeviceState);
      } else if (ev.type === 'task' && ev.task) {
        const task = ev.task as TaskInfo;
        setActiveTask(task.status === 'running' ? task : null);
        if (task.status !== 'running') {
          void loadState();
        }
      } else if (ev.type === 'log' && ev.entry) {
        setLogs((prev) => [...prev.slice(-500), ev.entry as LogEntry]);
      }
    });
    return unsub;
  }, [loadState]);

  const handleRefreshDevice = async () => {
    setRefreshing(true);
    try {
      const res = await api.refreshDevice();
      setDevice(res.device);
    } catch (err) {
      notify(err instanceof Error ? err.message : '刷新设备失败', 'warn');
    } finally {
      setRefreshing(false);
    }
  };

  const handleCancelTask = async () => {
    try {
      await api.cancelTask();
      notify('已发送任务中止信号', 'warn');
    } catch (err) {
      notify(err instanceof Error ? err.message : '中止失败', 'error');
    }
  };

  const handleSaveDataDir = useCallback(
    async (rawPath: string) => {
      if (!rawPath.trim()) {
        notify('请输入有效的数据目录绝对路径', 'warn');
        return;
      }
      setSavingDataDir(true);
      try {
        const res = await api.setDataDir(rawPath.trim());
        setState((prev) => (prev ? { ...prev, paths: res.paths } : prev));
        await loadState();
        notify(`已设置统一数据目录：${res.paths.data_dir}`, 'ok');
      } catch (err) {
        notify(err instanceof Error ? err.message : '保存数据目录失败', 'error');
      } finally {
        setSavingDataDir(false);
      }
    },
    [loadState, notify]
  );

  const handlePickDataDir = useCallback(async () => {
    try {
      const initial = state?.paths?.data_dir || state?.paths?.suggested_data_dir || '';
      const { path } = await api.selectFolderDialog(initial);
      if (path) {
        await handleSaveDataDir(path);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : '打开目录选择器失败', 'warn');
    }
  }, [handleSaveDataDir, notify, state?.paths?.data_dir, state?.paths?.suggested_data_dir]);

  const handleOpenFolder = useCallback(
    async (targetPath?: string) => {
      try {
        await api.openFolder(targetPath);
      } catch (err) {
        notify(err instanceof Error ? err.message : '打开目录失败', 'warn');
      }
    },
    [notify]
  );

  const busy = activeTask?.status === 'running';
  const paths = state?.paths ?? null;

  return (
    <>
      <Shell
        version={state?.version ?? '0.10.1'}
        activeTab={tab}
        onSelectTab={setTab}
        device={device}
        refreshing={refreshing}
        onRefreshDevice={handleRefreshDevice}
        activeTask={activeTask}
        logs={logs}
        onCancelTask={handleCancelTask}
        onClearLogs={() => setLogs([])}
        fontScale={fontScale}
        onChangeFontScale={updateFontScale}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
      >
        {paths && !paths.configured && (
          <DataDirCard
            paths={paths}
            variant="banner"
            saving={savingDataDir}
            onPickFolder={() => void handlePickDataDir()}
            onSavePath={(p) => void handleSaveDataDir(p)}
            onOpenFolder={(p) => void handleOpenFolder(p)}
          />
        )}
        {tab === 'dashboard' && (
          <DashboardPage
            device={device}
            pkg={state?.package ?? null}
            recentTasks={state?.recent_tasks ?? []}
            onNavigate={setTab}
          />
        )}
        {tab === 'package' && (
          <PackagePage
            pkg={state?.package ?? null}
            paths={paths}
            busy={busy}
            onRefreshState={() => void loadState()}
            onPickDataDir={() => void handlePickDataDir()}
            onOpenFolder={(p) => void handleOpenFolder(p)}
            onNotify={notify}
          />
        )}
        {tab === 'flash' && (
          <FlashPage pkg={state?.package ?? null} busy={busy} onNotify={notify} />
        )}
        {tab === 'safety' && (
          <SafetyPage
            device={device}
            pkg={state?.package ?? null}
            paths={paths}
            busy={busy}
            onPickDataDir={() => void handlePickDataDir()}
            onOpenFolder={(p) => void handleOpenFolder(p)}
            onNotify={notify}
          />
        )}
        {tab === 'root' && (
          <RootPage
            sources={state?.manager_sources ?? []}
            paths={paths}
            busy={busy}
            onPickDataDir={() => void handlePickDataDir()}
            onOpenFolder={(p) => void handleOpenFolder(p)}
            onNotify={notify}
          />
        )}
        {tab === 'tools' && (
          <ToolsPage
            device={device}
            paths={paths}
            savingDataDir={savingDataDir}
            busy={busy}
            onPickDataDir={() => void handlePickDataDir()}
            onSaveDataDir={(p) => void handleSaveDataDir(p)}
            onOpenFolder={(p) => void handleOpenFolder(p)}
            onNotify={notify}
          />
        )}
      </Shell>

      {/* 顶部浮层提示 */}
      {toast && (
        <div className="pointer-events-none fixed right-6 top-16 z-50">
          <div
            className={`rounded-xl border px-4 py-2.5 text-xs font-medium shadow-xl backdrop-blur-md ${
              toast.level === 'error'
                ? 'border-danger/60 bg-surface text-danger-ink shadow-danger/15'
                : toast.level === 'warn'
                  ? 'border-warn/60 bg-surface text-warn-ink'
                  : toast.level === 'ok'
                    ? 'border-ok/50 bg-surface text-ok-ink'
                    : 'border-info/50 bg-surface text-text-primary'
            }`}
          >
            {toast.text}
          </div>
        </div>
      )}
    </>
  );
}
