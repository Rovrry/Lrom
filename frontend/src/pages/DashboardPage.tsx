import {
  ArrowRight,
  CheckCircle,
  DeviceMobile,
  HardDrives,
  Lightning,
  Package,
  ShieldWarning,
  Wrench,
} from '@phosphor-icons/react';
import { formatBytes, type DeviceState, type PackageSummary, type TaskInfo } from '@/api/client';
import type { NavTab } from '@/components/Shell';

interface DashboardPageProps {
  device: DeviceState;
  pkg: PackageSummary | null;
  recentTasks: TaskInfo[];
  onNavigate: (tab: NavTab) => void;
}

export function DashboardPage({ device, pkg, recentTasks, onNavigate }: DashboardPageProps) {
  const steps = [
    {
      num: '01',
      title: '环境自检',
      desc: '确认 adb / fastboot 35+ 与 udev 权限规则就绪',
      tab: 'tools' as NavTab,
      icon: Wrench,
    },
    {
      num: '02',
      title: '校验并解包 ROM',
      desc: '拒绝增量包，流式提取一加全量镜像并核验 SHA-256',
      tab: 'package' as NavTab,
      icon: Package,
    },
    {
      num: '03',
      title: 'ARB 熔断预检',
      desc: '按 2026-12 一加实测库拦截高危降级，防止硬件黑砖',
      tab: 'safety' as NavTab,
      icon: ShieldWarning,
    },
    {
      num: '04',
      title: '预演并线刷',
      desc: '四档模式先干跑再写入，刷完绝不自动重启设备',
      tab: 'flash' as NavTab,
      icon: Lightning,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">一加线刷工作台概览</h1>
        <p className="mt-1 text-sm text-text-secondary">
          把「包校验 → 备份 → ARB 检查 → 预演 → 两阶段刷写」做成透明、可回退的桌面流程。
        </p>
      </div>

      {/* 顶部核心状态卡片 */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-border-subtle bg-surface p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
              <DeviceMobile size={18} weight="duotone" className="text-brand" aria-hidden="true" />
              <span>当前连接设备</span>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                device.present ? 'bg-ok/15 text-ok' : 'bg-surface-elevated text-text-muted'
              }`}
            >
              {device.present ? device.mode.toUpperCase() : '离线'}
            </span>
          </div>

          {device.present ? (
            <dl className="grid grid-cols-2 gap-y-2.5 text-xs">
              <div>
                <dt className="text-text-muted">设备型号</dt>
                <dd className="mt-0.5 font-mono text-sm font-semibold text-text-primary">
                  {device.model || '未知'}
                </dd>
              </div>
              <div>
                <dt className="text-text-muted">设备代号 / 槽位</dt>
                <dd className="mt-0.5 font-mono text-sm text-text-primary">
                  {device.codename || '-'} {device.slot ? `/ _${device.slot}` : ''}
                </dd>
              </div>
              <div className="col-span-2">
                <dt className="text-text-muted">系统版本号</dt>
                <dd className="mt-0.5 truncate font-mono text-text-secondary">
                  {device.build_id || '未读取（Fastboot 模式下属正常）'}
                </dd>
              </div>
            </dl>
          ) : (
            <p className="text-xs leading-relaxed text-text-secondary">
              暂未发现一加设备。连接直连 USB 接口（避免使用劣质 Hub），开启 USB 调试或手动进入 Bootloader / FastbootD 后将自动识别。
            </p>
          )}
        </div>

        <div className="rounded-2xl border border-border-subtle bg-surface p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
              <HardDrives size={18} weight="duotone" className="text-info" aria-hidden="true" />
              <span>当前 ROM 包</span>
            </div>
            {pkg && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  pkg.unpacked
                    ? 'bg-ok/15 text-ok'
                    : 'bg-warn/15 text-warn'
                }`}
              >
                {pkg.unpacked ? `已解包 ${pkg.unpacked_count} 镜像` : '尚未解包'}
              </span>
            )}
          </div>

          {pkg ? (
            <div className="space-y-2 text-xs">
              <div className="truncate font-mono text-sm font-semibold text-info">{pkg.name}</div>
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-text-secondary">
                <span>大小：{formatBytes(pkg.size_bytes)}</span>
                {pkg.product_name && <span>机型：{pkg.product_name}</span>}
                {pkg.android_version && <span>Android {pkg.android_version}</span>}
                {pkg.partition_count ? <span>分区：{pkg.partition_count} 个</span> : null}
              </div>
              <div className="truncate font-mono text-[11px] text-text-muted">{pkg.path}</div>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-xs text-text-secondary">
                尚未选择一加全量 OTA 包。前往「ROM 分析解包」通过原生文件选择器载入 `.zip` 全量包。
              </p>
              <button
                type="button"
                onClick={() => onNavigate('package')}
                className="inline-flex items-center gap-1.5 rounded-xl bg-brand px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-hover"
              >
                选择一加 ROM 包
                <ArrowRight size={14} aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* 推荐安全刷机流程 */}
      <div>
        <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-text-muted">
          标准安全刷机路径
        </h2>
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          {steps.map((s) => {
            const Icon = s.icon;
            return (
              <button
                key={s.num}
                type="button"
                onClick={() => onNavigate(s.tab)}
                className="group flex flex-col justify-between rounded-2xl border border-border-subtle bg-surface p-4 text-left transition-all duration-150 hover:border-border-strong hover:bg-surface-elevated"
              >
                <div>
                  <div className="mb-3 flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-brand">{s.num}</span>
                    <Icon
                      size={18}
                      weight="duotone"
                      className="text-text-muted transition-colors group-hover:text-text-primary"
                      aria-hidden="true"
                    />
                  </div>
                  <div className="text-sm font-semibold text-text-primary">{s.title}</div>
                  <p className="mt-1 text-xs leading-relaxed text-text-secondary">{s.desc}</p>
                </div>
                <div className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-info">
                  进入
                  <ArrowRight size={13} className="transition-transform group-hover:translate-x-0.5" />
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* 最近任务记录 */}
      {recentTasks.length > 0 && (
        <div className="rounded-2xl border border-border-subtle bg-surface p-5">
          <h2 className="mb-3 text-sm font-semibold text-text-primary">最近任务记录</h2>
          <div className="divide-y divide-border-subtle">
            {recentTasks.map((t) => (
              <div key={t.id} className="flex items-center justify-between py-2.5 text-xs">
                <div className="flex items-center gap-2.5">
                  <CheckCircle
                    size={15}
                    className={
                      t.status === 'ok'
                        ? 'text-ok'
                        : t.status === 'error'
                          ? 'text-danger'
                          : 'text-info'
                    }
                    aria-hidden="true"
                  />
                  <span className="font-medium text-text-primary">{t.title}</span>
                </div>
                <span className="font-mono text-text-muted">
                  {t.status} · {t.elapsed}s
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
