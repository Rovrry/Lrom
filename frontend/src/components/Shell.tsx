import { useEffect, useRef, useState } from 'react';
import {
  ArrowsClockwise,
  Cpu,
  Desktop,
  Gauge,
  Lightning,
  LockKey,
  LockKeyOpen,
  Minus,
  Moon,
  Package,
  Plus,
  ShieldWarning,
  SidebarSimple,
  StopCircle,
  Sun,
  TerminalWindow,
  TextAa,
  TrashSimple,
  Wrench,
  X,
} from '@phosphor-icons/react';
import type { DeviceState, LogEntry, TaskInfo } from '@/api/client';

export type NavTab = 'dashboard' | 'package' | 'flash' | 'safety' | 'root' | 'tools';
export type ThemePreference = 'auto' | 'dark' | 'light';

interface ShellProps {
  version: string;
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  device: DeviceState;
  refreshing: boolean;
  onRefreshDevice: () => void;
  activeTask: TaskInfo | null;
  logs: LogEntry[];
  onCancelTask: () => void;
  onClearLogs: () => void;
  fontScale: number;
  onChangeFontScale: (next: number) => void;
  themePreference: ThemePreference;
  onChangeThemePreference: (next: ThemePreference) => void;
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
  inspectorOpen: boolean;
  onToggleInspector: () => void;
  children: React.ReactNode;
}

interface NavItemDef {
  id: NavTab;
  label: string;
  shortTitle: string;
  icon: typeof Gauge;
  shortcut: string;
}

const NAV_GROUPS: { title: string; items: NavItemDef[] }[] = [
  {
    title: '刷机工作流',
    items: [
      { id: 'dashboard', label: '概览仪表盘', shortTitle: '概览仪表盘', icon: Gauge, shortcut: '1' },
      { id: 'package', label: 'ROM 分析解包', shortTitle: 'ROM 分析解包', icon: Package, shortcut: '2' },
      { id: 'flash', label: '一加线刷预演', shortTitle: '一加线刷预演', icon: Lightning, shortcut: '3' },
    ],
  },
  {
    title: '安全与维护',
    items: [
      { id: 'safety', label: '安全与 ARB', shortTitle: '安全与 ARB', icon: ShieldWarning, shortcut: '4' },
      { id: 'root', label: 'Root 管理', shortTitle: 'Root 管理', icon: Cpu, shortcut: '5' },
      { id: 'tools', label: '环境与设置', shortTitle: '环境与设置', icon: Wrench, shortcut: '6' },
    ],
  },
];

const TAB_TITLES: Record<NavTab, string> = {
  dashboard: '概览仪表盘',
  package: 'ROM 分析解包',
  flash: '一加线刷预演',
  safety: '安全与 ARB',
  root: 'Root 管理',
  tools: '环境与设置',
};

const MODE_META: Record<string, { label: string; dot: string; pill: string }> = {
  adb: {
    label: 'ADB',
    dot: 'bg-ok',
    pill: 'border-ok/30 bg-ok/10 text-ok',
  },
  fastboot: {
    label: 'Fastboot',
    dot: 'bg-info',
    pill: 'border-info/30 bg-info/10 text-info',
  },
  fastbootd: {
    label: 'FastbootD',
    dot: 'bg-info',
    pill: 'border-info/30 bg-info/10 text-info',
  },
  unauthorized: {
    label: '未授权',
    dot: 'bg-warn',
    pill: 'border-warn/30 bg-warn/10 text-warn',
  },
};

const LEVEL_TAG: Record<LogEntry['level'], { label: string; cls: string }> = {
  ok: { label: 'OK', cls: 'text-ok' },
  error: { label: 'ERR', cls: 'text-danger' },
  warn: { label: 'WARN', cls: 'text-warn' },
  info: { label: 'INFO', cls: 'text-info' },
};

export function Shell({
  version,
  activeTab,
  onSelectTab,
  device,
  refreshing,
  onRefreshDevice,
  activeTask,
  logs,
  onCancelTask,
  onClearLogs,
  fontScale,
  onChangeFontScale,
  themePreference,
  onChangeThemePreference,
  sidebarOpen,
  onToggleSidebar,
  inspectorOpen,
  onToggleInspector,
  children,
}: ShellProps) {
  const [prefsOpen, setPrefsOpen] = useState(false);
  const prefsRef = useRef<HTMLDivElement | null>(null);
  const logEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (inspectorOpen) {
      logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs.length, inspectorOpen]);

  useEffect(() => {
    if (!prefsOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (prefsRef.current && !prefsRef.current.contains(e.target as Node)) {
        setPrefsOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setPrefsOpen(false);
    };
    window.addEventListener('mousedown', onPointerDown);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('mousedown', onPointerDown);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [prefsOpen]);

  const modeMeta = MODE_META[device.mode] ?? {
    label: '未连接',
    dot: 'bg-text-muted',
    pill: 'border-border-subtle bg-surface-elevated text-text-muted',
  };

  const taskRunning = activeTask?.status === 'running';

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-canvas text-text-primary">
      {/* 左侧可折叠分组侧边栏（浮动功能层毛玻璃） */}
      {sidebarOpen && (
        <aside
          className="glass-chrome flex w-60 shrink-0 flex-col border-r border-border-subtle"
          aria-label="主导航侧边栏"
        >
          <div className="flex h-13 items-center gap-2.5 border-b border-border-subtle px-4">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand font-mono text-xs font-bold text-white shadow-xs">
              L
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold tracking-tight text-text-primary">Lrom</span>
                <span className="rounded-md bg-surface-elevated px-1.5 py-0.5 font-mono text-xs text-text-secondary">
                  v{version}
                </span>
              </div>
            </div>
          </div>

          <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="主导航">
            {NAV_GROUPS.map((group) => (
              <div key={group.title}>
                <div className="mb-1.5 px-2.5 text-xs font-semibold tracking-wide text-text-muted">
                  {group.title}
                </div>
                <div className="space-y-0.5">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const active = activeTab === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => onSelectTab(item.id)}
                        aria-current={active ? 'page' : undefined}
                        className={`group relative flex h-9 w-full items-center gap-2.5 rounded-xl px-2.5 text-left text-sm transition-colors ${
                          active
                            ? 'bg-surface-elevated font-semibold text-text-primary shadow-2xs'
                            : 'font-medium text-text-secondary hover:bg-surface-hover/65 hover:text-text-primary'
                        }`}
                      >
                        <Icon
                          size={18}
                          weight={active ? 'duotone' : 'regular'}
                          className={
                            active
                              ? 'shrink-0 text-brand'
                              : 'shrink-0 text-text-muted group-hover:text-text-secondary'
                          }
                          aria-hidden="true"
                        />
                        <span className="min-w-0 flex-1 truncate">{item.label}</span>
                        <span className="font-mono text-xs text-text-muted opacity-0 transition-opacity group-hover:opacity-100">
                          ^{item.shortcut}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </aside>
      )}

      {/* 右侧主区域：顶部三段式工具栏 + (主画布 | 右侧日志检查器) */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* 顶部三段式毛玻璃工具栏 */}
        <header className="glass-chrome z-20 flex h-13 shrink-0 items-center justify-between gap-3 border-b border-border-subtle px-4">
          {/* 1. 前导区：侧边栏开关 + 当前视图标题 */}
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              onClick={onToggleSidebar}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              title={sidebarOpen ? '收起侧边栏 (Ctrl+B)' : '展开侧边栏 (Ctrl+B)'}
              aria-label={sidebarOpen ? '收起侧边栏' : '展开侧边栏'}
              aria-pressed={sidebarOpen}
            >
              <SidebarSimple size={18} weight={sidebarOpen ? 'duotone' : 'regular'} />
            </button>
            <h2 className="truncate text-sm font-semibold tracking-tight text-text-primary">
              {TAB_TITLES[activeTab]}
            </h2>
          </div>

          {/* 2. 居中区：硬件遥测胶囊 + 运行中任务进度胶囊 */}
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex min-w-0 items-center gap-2 rounded-full border border-border-subtle bg-surface/80 px-3 py-1 text-xs">
              <span
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold ${modeMeta.pill}`}
              >
                <span className={`h-1.5 w-1.5 rounded-full ${modeMeta.dot}`} />
                {modeMeta.label}
              </span>

              {device.present ? (
                <div className="flex min-w-0 items-center gap-2">
                  <span className="truncate font-mono font-semibold text-text-primary">
                    {device.model || device.codename || 'OnePlus'}
                  </span>
                  {device.slot && (
                    <span className="hidden rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-xs text-info sm:inline">
                      _{device.slot}
                    </span>
                  )}
                  {device.locked === '0' && (
                    <span className="hidden items-center gap-1 text-xs text-ok md:inline-flex">
                      <LockKeyOpen size={13} aria-hidden="true" />
                      BL 解锁
                    </span>
                  )}
                  {device.locked === '1' && (
                    <span className="hidden items-center gap-1 text-xs text-danger md:inline-flex">
                      <LockKey size={13} aria-hidden="true" />
                      BL 锁定
                    </span>
                  )}
                </div>
              ) : (
                <span className="hidden truncate text-xs text-text-muted md:inline">
                  等待连接一加设备
                </span>
              )}
            </div>

            {taskRunning && activeTask && (
              <div className="flex items-center gap-2 rounded-full border border-brand/35 bg-brand/10 px-3 py-1 text-xs">
                <span className="max-w-[140px] truncate font-medium text-text-primary">
                  {activeTask.title}
                </span>
                <div className="h-1.5 w-20 overflow-hidden rounded-full bg-surface-elevated">
                  <div
                    className="h-full rounded-full bg-brand transition-all duration-200"
                    style={{ width: `${Math.max(4, Math.round(activeTask.progress * 100))}%` }}
                  />
                </div>
                <span className="tabular-nums font-mono text-xs font-semibold text-text-primary">
                  {Math.round(activeTask.progress * 100)}%
                </span>
                <button
                  type="button"
                  onClick={onCancelTask}
                  className="inline-flex h-6 items-center gap-1 rounded-full bg-danger px-2 text-xs font-semibold text-white transition-opacity hover:opacity-90"
                  title="中止当前任务"
                >
                  <StopCircle size={13} weight="bold" aria-hidden="true" />
                  中止
                </button>
              </div>
            )}
          </div>

          {/* 3. 尾随区：显示偏好 (Aa) 弹出菜单 + 刷新设备 + 日志检查器开关 */}
          <div className="flex shrink-0 items-center gap-1">
            <div className="relative" ref={prefsRef}>
              <button
                type="button"
                onClick={() => setPrefsOpen((v) => !v)}
                className={`flex h-8 items-center gap-1 rounded-lg px-2.5 text-xs font-medium transition-colors ${
                  prefsOpen
                    ? 'bg-surface-elevated text-text-primary'
                    : 'text-text-secondary hover:bg-surface-hover hover:text-text-primary'
                }`}
                title="显示偏好：外观与字体缩放"
                aria-label="显示偏好"
                aria-expanded={prefsOpen}
                aria-haspopup="dialog"
              >
                <TextAa size={17} aria-hidden="true" />
                <span className="tabular-nums hidden font-mono sm:inline">
                  {Math.round(fontScale * 100)}%
                </span>
              </button>

              {prefsOpen && (
                <div
                  role="dialog"
                  aria-label="显示偏好设置"
                  className="glass-popover absolute right-0 top-10 z-40 w-72 rounded-2xl border border-border-strong p-4"
                >
                  <div className="space-y-4">
                    <div>
                      <div className="mb-2 text-xs font-semibold text-text-secondary">外观模式</div>
                      <div
                        className="grid grid-cols-3 gap-1 rounded-xl border border-border-subtle bg-canvas/80 p-1"
                        role="radiogroup"
                        aria-label="外观模式"
                      >
                        {(
                          [
                            ['auto', '自动', Desktop],
                            ['dark', '暗色', Moon],
                            ['light', '亮色', Sun],
                          ] as const
                        ).map(([val, label, Icon]) => {
                          const active = themePreference === val;
                          return (
                            <button
                              key={val}
                              type="button"
                              role="radio"
                              aria-checked={active}
                              onClick={() => onChangeThemePreference(val)}
                              className={`flex h-8 items-center justify-center gap-1.5 rounded-lg text-xs font-medium transition-colors ${
                                active
                                  ? 'bg-surface text-text-primary shadow-xs'
                                  : 'text-text-secondary hover:text-text-primary'
                              }`}
                            >
                              <Icon size={14} weight={active ? 'duotone' : 'regular'} aria-hidden="true" />
                              {label}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div>
                      <div className="mb-2 flex items-center justify-between text-xs">
                        <span className="font-semibold text-text-secondary">文字缩放</span>
                        <span className="tabular-nums font-mono text-text-muted">
                          {Math.round(fontScale * 100)}%
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onChangeFontScale(fontScale - 0.1)}
                          disabled={fontScale <= 0.85}
                          className="flex h-8 w-9 items-center justify-center rounded-lg border border-border-strong bg-surface-elevated text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-35"
                          aria-label="缩小字体"
                        >
                          <Minus size={14} weight="bold" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onChangeFontScale(1.1)}
                          className="h-8 flex-1 rounded-lg border border-border-subtle bg-canvas text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
                          title="重置为默认 110% (Ctrl+0)"
                        >
                          重置默认 (110%)
                        </button>
                        <button
                          type="button"
                          onClick={() => onChangeFontScale(fontScale + 0.1)}
                          disabled={fontScale >= 1.5}
                          className="flex h-8 w-9 items-center justify-center rounded-lg border border-border-strong bg-surface-elevated text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-35"
                          aria-label="放大字体"
                        >
                          <Plus size={14} weight="bold" />
                        </button>
                      </div>
                    </div>

                    <div className="border-t border-border-subtle pt-3 text-xs text-text-muted">
                      快捷键：<code className="font-mono text-text-secondary">Ctrl+B</code> 侧栏 ·{' '}
                      <code className="font-mono text-text-secondary">Ctrl+J</code> 日志 ·{' '}
                      <code className="font-mono text-text-secondary">Ctrl+1~6</code> 切页
                    </div>
                  </div>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={onRefreshDevice}
              disabled={refreshing}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary disabled:opacity-50"
              title="刷新已连接的一加设备"
              aria-label="刷新设备"
            >
              <ArrowsClockwise size={17} className={refreshing ? 'animate-spin' : ''} />
            </button>

            <button
              type="button"
              onClick={onToggleInspector}
              className={`relative flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-xs font-medium transition-colors ${
                inspectorOpen
                  ? 'bg-surface-elevated text-text-primary'
                  : 'text-text-secondary hover:bg-surface-hover hover:text-text-primary'
              }`}
              title={inspectorOpen ? '收起实时日志栏 (Ctrl+J)' : '展开实时日志栏 (Ctrl+J)'}
              aria-label={inspectorOpen ? '收起实时日志栏' : '展开实时日志栏'}
              aria-pressed={inspectorOpen}
            >
              <TerminalWindow
                size={17}
                weight={inspectorOpen ? 'duotone' : 'regular'}
                className={taskRunning ? 'text-brand' : undefined}
                aria-hidden="true"
              />
              <span className="hidden sm:inline">日志</span>
              {logs.length > 0 && (
                <span className="tabular-nums rounded-full bg-surface-hover px-1.5 py-0.5 font-mono text-xs text-text-secondary">
                  {logs.length}
                </span>
              )}
            </button>
          </div>
        </header>

        {/* 中央工作区 + 右侧可折叠日志检查器 */}
        <div className="flex min-h-0 flex-1 overflow-hidden">
          <main className="min-w-0 flex-1 overflow-y-auto px-6 py-6 lg:px-8">
            <div className="mx-auto w-full max-w-[1440px]">{children}</div>
          </main>

          {inspectorOpen && (
            <aside
              className="glass-chrome flex w-[340px] shrink-0 flex-col border-l border-border-subtle xl:w-[380px]"
              aria-label="实时任务日志检查器"
            >
              <div className="flex h-11 shrink-0 items-center justify-between gap-2 border-b border-border-subtle px-4">
                <div className="flex min-w-0 items-center gap-2">
                  <TerminalWindow size={16} weight="duotone" className="shrink-0 text-info" aria-hidden="true" />
                  <span className="truncate text-xs font-semibold text-text-primary">实时任务日志</span>
                  <span className="tabular-nums rounded-md bg-surface-elevated px-1.5 py-0.5 font-mono text-xs text-text-muted">
                    {logs.length}
                  </span>
                </div>
                <div className="flex items-center gap-1">
                  {logs.length > 0 && (
                    <button
                      type="button"
                      onClick={onClearLogs}
                      className="flex h-7 w-7 items-center justify-center rounded-lg text-text-muted transition-colors hover:bg-surface-hover hover:text-text-primary"
                      title="清空日志"
                      aria-label="清空日志"
                    >
                      <TrashSimple size={14} />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={onToggleInspector}
                    className="flex h-7 w-7 items-center justify-center rounded-lg text-text-muted transition-colors hover:bg-surface-hover hover:text-text-primary"
                    title="收起日志检查器 (Ctrl+J)"
                    aria-label="收起日志检查器"
                  >
                    <X size={14} />
                  </button>
                </div>
              </div>

              {activeTask && (
                <div className="border-b border-border-subtle bg-surface/60 px-4 py-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold text-text-primary">{activeTask.title}</span>
                    <span className="tabular-nums shrink-0 font-mono text-text-secondary">
                      {Math.round(activeTask.progress * 100)}%
                    </span>
                  </div>
                  {activeTask.stage && (
                    <div className="mt-0.5 truncate text-text-muted">{activeTask.stage}</div>
                  )}
                </div>
              )}

              <div className="min-h-0 flex-1 overflow-y-auto bg-canvas/85 px-4 py-3 font-mono text-xs">
                {logs.length === 0 ? (
                  <div className="flex h-full flex-col items-center justify-center text-center text-text-muted">
                    <TerminalWindow size={26} weight="duotone" className="mb-2 opacity-60" aria-hidden="true" />
                    <p className="max-w-[240px] leading-relaxed">
                      暂无任务输出。执行解包、预演、备份或刷写时将在此实时滚动日志。
                    </p>
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    {logs.map((entry, idx) => {
                      const meta = LEVEL_TAG[entry.level] ?? LEVEL_TAG.info;
                      return (
                        <div key={idx} className="flex items-start gap-2 leading-relaxed">
                          <span className={`shrink-0 font-semibold ${meta.cls}`}>[{meta.label}]</span>
                          <span className="min-w-0 flex-1 break-words whitespace-pre-wrap text-text-secondary">
                            {entry.text}
                          </span>
                        </div>
                      );
                    })}
                    <div ref={logEndRef} />
                  </div>
                )}
              </div>
            </aside>
          )}
        </div>
      </div>
    </div>
  );
}
