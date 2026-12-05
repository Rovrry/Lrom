import { useEffect, useRef, useState } from 'react';
import {
  ArrowsClockwise,
  CaretDown,
  CaretUp,
  Cpu,
  Gauge,
  Lightning,
  LockKey,
  LockKeyOpen,
  Minus,
  Moon,
  Package,
  Plus,
  ShieldCheck,
  ShieldWarning,
  StopCircle,
  Sun,
  TerminalWindow,
  TextAa,
  Wrench,
} from '@phosphor-icons/react';
import type { DeviceState, LogEntry, TaskInfo } from '@/api/client';

export type NavTab = 'dashboard' | 'package' | 'flash' | 'safety' | 'root' | 'tools';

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
  theme: 'dark' | 'light';
  onToggleTheme: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: { id: NavTab; label: string; hint: string; icon: typeof Gauge }[] = [
  { id: 'dashboard', label: '概览仪表盘', hint: '状态与快捷流', icon: Gauge },
  { id: 'package', label: 'ROM 分析解包', hint: '全量校验与分区', icon: Package },
  { id: 'flash', label: '一加线刷预演', hint: '四档模式与干跑', icon: Lightning },
  { id: 'safety', label: '安全与 ARB', hint: '防砖熔断与备份', icon: ShieldWarning },
  { id: 'root', label: 'Root 管理', hint: '管理器与回滚', icon: Cpu },
  { id: 'tools', label: '自检与救砖', hint: '环境 / FBD / 重启', icon: Wrench },
];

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
  theme,
  onToggleTheme,
  children,
}: ShellProps) {
  const [consoleOpen, setConsoleOpen] = useState(false);
  const logEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (activeTask?.status === 'running') {
      setConsoleOpen(true);
    }
  }, [activeTask?.id, activeTask?.status]);

  useEffect(() => {
    if (consoleOpen) {
      logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs.length, consoleOpen]);

  const modeMeta = MODE_META[device.mode] ?? {
    label: '未连接',
    dot: 'bg-danger',
    pill: 'border-danger/30 bg-danger/10 text-danger',
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-canvas text-text-primary">
      {/* 左侧导航栏 */}
      <aside className="flex w-64 shrink-0 flex-col border-r border-border-subtle bg-sidebar">
        <div className="flex h-14 items-center gap-3 border-b border-border-subtle px-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand font-mono text-sm font-bold text-white shadow-sm shadow-brand/30">
            L
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold tracking-tight text-text-primary">Lrom</span>
              <span className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-[0.7rem] text-text-secondary">
                v{version}
              </span>
            </div>
            <p className="truncate text-xs text-text-muted">OnePlus Linux Toolkit</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3" aria-label="主导航">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`group relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-150 ${
                  active
                    ? 'bg-surface-elevated text-text-primary shadow-xs'
                    : 'text-text-secondary hover:bg-surface-hover/60 hover:text-text-primary'
                }`}
              >
                {active && (
                  <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-brand" />
                )}
                <Icon
                  size={20}
                  weight={active ? 'duotone' : 'regular'}
                  className={active ? 'text-brand' : 'text-text-muted group-hover:text-text-secondary'}
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-medium leading-tight">{item.label}</div>
                  <div className="truncate text-xs text-text-muted">{item.hint}</div>
                </div>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-border-subtle p-3">
          <div className="rounded-xl border border-border-subtle bg-surface p-3 text-xs text-text-secondary">
            <div className="mb-1 flex items-center gap-1.5 font-medium text-text-primary">
              <ShieldCheck size={15} weight="duotone" className="text-ok" aria-hidden="true" />
              <span>离线优先 · 零遥测</span>
            </div>
            <p className="leading-relaxed text-text-muted">
              专注一加设备安全刷写，所有流程完成后均不自动重启设备。
            </p>
          </div>
        </div>
      </aside>

      {/* 右侧主区 */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* 顶部实时设备遥测栏 */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border-subtle bg-sidebar/90 px-6">
          <div className="flex min-w-0 items-center gap-3">
            <span
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${modeMeta.pill}`}
            >
              <span className={`h-2 w-2 rounded-full ${modeMeta.dot}`} />
              {modeMeta.label}
            </span>

            {device.present ? (
              <div className="flex min-w-0 items-center gap-2.5 text-sm">
                <span className="font-mono font-semibold text-text-primary">
                  {device.model || device.codename || 'OnePlus'}
                </span>
                {device.slot && (
                  <span className="rounded-md bg-surface-elevated px-2 py-0.5 font-mono text-xs text-info">
                    Slot _{device.slot}
                  </span>
                )}
                {device.android_version && (
                  <span className="text-xs text-text-secondary">Android {device.android_version}</span>
                )}
                {device.locked === '0' && (
                  <span className="inline-flex items-center gap-1 rounded-md bg-ok/10 px-2 py-0.5 text-xs text-ok">
                    <LockKeyOpen size={13} aria-hidden="true" />
                    BL 已解锁
                  </span>
                )}
                {device.locked === '1' && (
                  <span className="inline-flex items-center gap-1 rounded-md bg-danger/15 px-2 py-0.5 text-xs text-danger">
                    <LockKey size={13} aria-hidden="true" />
                    BL 已锁定
                  </span>
                )}
              </div>
            ) : (
              <span className="truncate text-xs text-text-muted">
                请连接一加数据线并开启 USB 调试，或进入 Fastboot / FastbootD 模式
              </span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-2.5">
            {/* 暗色 / 亮色主题一键切换 */}
            <button
              type="button"
              onClick={onToggleTheme}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover"
              title={theme === 'dark' ? '切换至亮色主题' : '切换至暗色主题'}
              aria-label={theme === 'dark' ? '切换至亮色主题' : '切换至暗色主题'}
            >
              {theme === 'dark' ? (
                <>
                  <Sun size={14} weight="duotone" className="text-warn" aria-hidden="true" />
                  <span>亮色</span>
                </>
              ) : (
                <>
                  <Moon size={14} weight="duotone" className="text-info" aria-hidden="true" />
                  <span>暗色</span>
                </>
              )}
            </button>

            {/* 全局字体缩放控件（支持快捷键 Ctrl + / - / 0） */}
            <div
              className="inline-flex items-center rounded-xl border border-border-strong bg-surface-elevated p-0.5 text-xs"
              role="group"
              aria-label="字体缩放"
            >
              <span className="pl-2 pr-1 text-text-muted" title="字体缩放 (Ctrl + / - / 0)">
                <TextAa size={14} aria-hidden="true" />
              </span>
              <button
                type="button"
                onClick={() => onChangeFontScale(fontScale - 0.1)}
                disabled={fontScale <= 0.85}
                className="rounded-lg p-1 text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary disabled:opacity-35"
                title="缩小字体 (Ctrl -)"
                aria-label="缩小字体"
              >
                <Minus size={13} weight="bold" />
              </button>
              <button
                type="button"
                onClick={() => onChangeFontScale(1.1)}
                className="min-w-[3.2rem] rounded-lg px-1.5 py-0.5 text-center font-mono text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover"
                title="点击重置为默认 110% (Ctrl 0)"
              >
                {Math.round(fontScale * 100)}%
              </button>
              <button
                type="button"
                onClick={() => onChangeFontScale(fontScale + 0.1)}
                disabled={fontScale >= 1.5}
                className="rounded-lg p-1 text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary disabled:opacity-35"
                title="放大字体 (Ctrl +)"
                aria-label="放大字体"
              >
                <Plus size={13} weight="bold" />
              </button>
            </div>

            <button
              type="button"
              onClick={onRefreshDevice}
              disabled={refreshing}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-50"
            >
              <ArrowsClockwise
                size={14}
                className={refreshing ? 'animate-spin' : ''}
                aria-hidden="true"
              />
              刷新设备
            </button>
          </div>
        </header>

        {/* 页面内容区（拉宽至 1440px，充分利用宽屏空间） */}
        <main className="min-h-0 flex-1 overflow-y-auto px-8 py-6">
          <div className="mx-auto w-full max-w-[1440px]">{children}</div>
        </main>

        {/* 底部实时任务控制台抽屉 */}
        <section className="shrink-0 border-t border-border-subtle bg-sidebar">
          <div className="flex h-10 items-center justify-between gap-4 px-5">
            <button
              type="button"
              onClick={() => setConsoleOpen((v) => !v)}
              className="flex min-w-0 items-center gap-2.5 text-xs text-text-secondary hover:text-text-primary"
            >
              <TerminalWindow size={16} className="text-info" aria-hidden="true" />
              <span className="font-medium text-text-primary">实时任务日志</span>
              {activeTask ? (
                <span className="truncate font-mono text-[11px] text-text-secondary">
                  {activeTask.title} · {activeTask.stage || activeTask.status}
                </span>
              ) : (
                <span className="text-[11px] text-text-muted">
                  共 {logs.length} 条记录
                </span>
              )}
              {consoleOpen ? <CaretDown size={14} /> : <CaretUp size={14} />}
            </button>

            <div className="flex items-center gap-3">
              {activeTask?.status === 'running' && (
                <>
                  <div className="h-1.5 w-36 overflow-hidden rounded-full bg-surface-elevated">
                    <div
                      className="h-full rounded-full bg-brand transition-all duration-200"
                      style={{ width: `${Math.max(4, Math.round(activeTask.progress * 100))}%` }}
                    />
                  </div>
                  <span className="font-mono text-[11px] text-text-secondary">
                    {Math.round(activeTask.progress * 100)}%
                  </span>
                  <button
                    type="button"
                    onClick={onCancelTask}
                    className="inline-flex items-center gap-1 rounded-lg bg-danger/15 px-2 py-1 text-[11px] font-medium text-danger hover:bg-danger/25"
                  >
                    <StopCircle size={13} aria-hidden="true" />
                    中止
                  </button>
                </>
              )}
              {consoleOpen && logs.length > 0 && (
                <button
                  type="button"
                  onClick={onClearLogs}
                  className="text-[11px] text-text-muted hover:text-text-primary"
                >
                  清空日志
                </button>
              )}
            </div>
          </div>

          {consoleOpen && (
            <div className="h-44 overflow-y-auto border-t border-border-subtle bg-canvas px-5 py-2.5 font-mono text-xs">
              {logs.length === 0 ? (
                <p className="text-text-muted">暂无任务输出。执行解包、预演、备份或刷写时将在此实时滚动日志。</p>
              ) : (
                logs.map((entry, idx) => {
                  const color =
                    entry.level === 'error'
                      ? 'text-danger'
                      : entry.level === 'warn'
                        ? 'text-warn'
                        : entry.level === 'ok'
                          ? 'text-ok'
                          : 'text-text-secondary';
                  return (
                    <div key={idx} className={`leading-relaxed whitespace-pre-wrap ${color}`}>
                      {entry.text}
                    </div>
                  );
                })
              )}
              <div ref={logEndRef} />
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
