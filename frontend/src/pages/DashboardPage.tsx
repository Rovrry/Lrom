import {
  ArrowRight,
  ArrowSquareOut,
  CaretRight,
  CheckCircle,
  ClockCounterClockwise,
  DeviceMobile,
  FolderOpen,
  HardDrives,
  Lightning,
  Package,
  ShieldWarning,
  WarningCircle,
  Wrench,
} from '@phosphor-icons/react';
import {
  formatBytes,
  type DataPaths,
  type DeviceState,
  type PackageSummary,
  type TaskInfo,
} from '@/api/client';
import type { NavTab } from '@/components/Shell';

interface DashboardPageProps {
  device: DeviceState;
  pkg: PackageSummary | null;
  paths: DataPaths | null;
  recentTasks: TaskInfo[];
  onNavigate: (tab: NavTab) => void;
  onOpenFolder: (path?: string) => void;
}

export function DashboardPage({
  device,
  pkg,
  paths,
  recentTasks,
  onNavigate,
  onOpenFolder,
}: DashboardPageProps) {
  const steps = [
    {
      step: 1,
      title: '环境与数据目录自检',
      desc: '确认 adb / fastboot 35+、udev 权限规则与统一自定义数据目录已就绪',
      tab: 'tools' as NavTab,
      icon: Wrench,
      done: Boolean(paths?.configured),
    },
    {
      step: 2,
      title: '校验并解包一加全量 ROM',
      desc: '自动识别并拦截增量包，流式提取分区镜像并校验 SHA-256',
      tab: 'package' as NavTab,
      icon: Package,
      done: Boolean(pkg?.unpacked),
    },
    {
      step: 3,
      title: 'ARB 防降级熔断预检与备份',
      desc: '核对 2026-12 一加社区实测 ARB 表并备份本机不可再生分区',
      tab: 'safety' as NavTab,
      icon: ShieldWarning,
      done: false,
    },
    {
      step: 4,
      title: '预演并执行两阶段线刷',
      desc: '四档模式先只读干跑再写入，刷写结束后绝不自动重启设备',
      tab: 'flash' as NavTab,
      icon: Lightning,
      done: false,
    },
  ];

  return (
    <div className="space-y-6">
      {/* 标志性视觉锚点：一体化硬件与 ROM 就绪遥测面板 */}
      <section
        aria-label="工作台就绪遥测"
        className="surface-card overflow-hidden rounded-2xl border border-border-subtle"
      >
        <div className="grid divide-y divide-border-subtle md:grid-cols-3 md:divide-x md:divide-y-0">
          {/* 1. 设备连接状态 */}
          <div className="p-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-text-secondary">
                <DeviceMobile size={16} weight="duotone" className="text-info" aria-hidden="true" />
                <span>目标一加设备</span>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  device.present
                    ? 'bg-ok/15 text-ok'
                    : 'bg-surface-elevated text-text-muted'
                }`}
              >
                {device.present ? device.mode.toUpperCase() : '离线'}
              </span>
            </div>

            {device.present ? (
              <div className="mt-3 space-y-1.5">
                <div className="flex items-baseline gap-2">
                  <span className="font-mono text-lg font-bold tracking-tight text-text-primary">
                    {device.model || '未知型号'}
                  </span>
                  {device.slot && (
                    <span className="font-mono text-xs text-info">Slot _{device.slot}</span>
                  )}
                </div>
                <div className="truncate font-mono text-xs text-text-secondary" title={device.build_id}>
                  {device.codename || '-'} · {device.build_id || 'Fastboot 模式'}
                </div>
              </div>
            ) : (
              <p className="mt-3 text-xs leading-relaxed text-text-secondary">
                连接直连 USB 接口并开启 USB 调试，或手动进入 Bootloader / FastbootD 自动识别。
              </p>
            )}
          </div>

          {/* 2. 当前 ROM 包状态 */}
          <div className="p-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-text-secondary">
                <HardDrives size={16} weight="duotone" className="text-info" aria-hidden="true" />
                <span>当前 ROM 包</span>
              </div>
              {pkg ? (
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                    pkg.unpacked ? 'bg-ok/15 text-ok' : 'bg-warn/15 text-warn'
                  }`}
                >
                  {pkg.unpacked ? `已解包 ${pkg.unpacked_count} 镜像` : '尚未解包'}
                </span>
              ) : (
                <span className="rounded-full bg-surface-elevated px-2.5 py-0.5 text-xs text-text-muted">
                  未载入
                </span>
              )}
            </div>

            {pkg ? (
              <div className="mt-3 space-y-1.5">
                <div className="truncate font-mono text-sm font-semibold text-text-primary" title={pkg.name}>
                  {pkg.name}
                </div>
                <div className="tabular-nums flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-text-secondary">
                  <span>{formatBytes(pkg.size_bytes)}</span>
                  {pkg.product_name && <span>{pkg.product_name}</span>}
                  {pkg.android_version && <span>Android {pkg.android_version}</span>}
                </div>
              </div>
            ) : (
              <div className="mt-3 flex items-center justify-between gap-2">
                <span className="text-xs text-text-secondary">尚未载入一加全量 OTA 包</span>
                <button
                  type="button"
                  onClick={() => onNavigate('package')}
                  className="inline-flex h-8 shrink-0 items-center gap-1 rounded-lg bg-brand px-3 text-xs font-semibold text-white transition-colors hover:bg-brand-hover"
                >
                  选择 ROM
                  <ArrowRight size={13} aria-hidden="true" />
                </button>
              </div>
            )}
          </div>

          {/* 3. 自定义数据目录状态 */}
          <div className="p-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-text-secondary">
                <FolderOpen size={16} weight="duotone" className="text-info" aria-hidden="true" />
                <span>统一数据目录</span>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  paths?.configured ? 'bg-ok/15 text-ok' : 'bg-warn/15 text-warn'
                }`}
              >
                {paths?.configured ? '已配置' : '待设置'}
              </span>
            </div>

            {paths?.configured ? (
              <div className="mt-3 flex items-end justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate font-mono text-sm font-semibold text-text-primary" title={paths.data_dir}>
                    {paths.data_dir}
                  </div>
                  <div className="mt-0.5 text-xs text-text-muted">
                    work / root-work / backups
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onOpenFolder(paths.data_dir)}
                  className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-border-subtle bg-surface-elevated text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
                  title="在文件管理器中打开数据目录"
                  aria-label="打开数据目录"
                >
                  <ArrowSquareOut size={15} />
                </button>
              </div>
            ) : (
              <p className="mt-3 text-xs leading-relaxed text-text-secondary">
                请在上方引导栏选择自定义目录，统一管理解包、Root 与备份文件。
              </p>
            )}
          </div>
        </div>
      </section>

      {/* 自适应双栏工作区：左 7 列标准流程清单 + 右 5 列最近任务 */}
      <div className="grid gap-5 xl:grid-cols-12">
        <section className="surface-card rounded-2xl border border-border-subtle xl:col-span-7">
          <div className="flex items-center justify-between border-b border-border-subtle px-5 py-3.5">
            <div>
              <h1 className="text-sm font-semibold text-text-primary">标准安全刷机流程</h1>
              <p className="mt-0.5 text-xs text-text-secondary">
                透明、可回退的一加线刷链路，任一环节均可独立验证
              </p>
            </div>
          </div>

          <div className="divide-y divide-border-subtle">
            {steps.map((s) => {
              const Icon = s.icon;
              return (
                <button
                  key={s.step}
                  type="button"
                  onClick={() => onNavigate(s.tab)}
                  className="group flex w-full items-center gap-4 px-5 py-4 text-left transition-colors hover:bg-surface-elevated/70"
                >
                  <div
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border ${
                      s.done
                        ? 'border-ok/35 bg-ok/12 text-ok'
                        : 'border-border-subtle bg-surface-elevated text-text-secondary group-hover:text-text-primary'
                    }`}
                  >
                    {s.done ? (
                      <CheckCircle size={18} weight="duotone" aria-hidden="true" />
                    ) : (
                      <Icon size={18} weight="duotone" aria-hidden="true" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-text-primary">{s.title}</span>
                      {s.done && (
                        <span className="rounded-md bg-ok/12 px-1.5 py-0.5 text-xs font-medium text-ok">
                          已就绪
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs leading-relaxed text-text-secondary">{s.desc}</p>
                  </div>
                  <CaretRight
                    size={16}
                    className="shrink-0 text-text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-text-primary"
                    aria-hidden="true"
                  />
                </button>
              );
            })}
          </div>
        </section>

        <section className="surface-card flex flex-col rounded-2xl border border-border-subtle xl:col-span-5">
          <div className="flex items-center justify-between border-b border-border-subtle px-5 py-3.5">
            <div className="flex items-center gap-2">
              <ClockCounterClockwise size={16} weight="duotone" className="text-info" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-text-primary">最近任务记录</h2>
            </div>
            <span className="tabular-nums text-xs text-text-muted">{recentTasks.length} 条</span>
          </div>

          {recentTasks.length === 0 ? (
            <div className="flex flex-1 flex-col items-center justify-center px-6 py-10 text-center">
              <ClockCounterClockwise size={28} weight="duotone" className="mb-2 text-text-muted opacity-65" aria-hidden="true" />
              <p className="text-xs font-medium text-text-secondary">尚无历史任务</p>
              <p className="mt-1 text-xs text-text-muted">
                执行 ROM 解包、分区备份或线刷后将在此汇总耗时与状态
              </p>
            </div>
          ) : (
            <div className="divide-y divide-border-subtle">
              {recentTasks.map((t) => (
                <div key={t.id} className="flex items-center justify-between gap-3 px-5 py-3 text-xs">
                  <div className="flex min-w-0 items-center gap-2.5">
                    {t.status === 'ok' ? (
                      <CheckCircle size={16} weight="duotone" className="shrink-0 text-ok" aria-hidden="true" />
                    ) : (
                      <WarningCircle
                        size={16}
                        weight="duotone"
                        className={t.status === 'error' ? 'shrink-0 text-danger' : 'shrink-0 text-info'}
                        aria-hidden="true"
                      />
                    )}
                    <span className="truncate font-medium text-text-primary">{t.title}</span>
                  </div>
                  <span className="tabular-nums shrink-0 font-mono text-text-muted">
                    {t.status} · {t.elapsed}s
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
