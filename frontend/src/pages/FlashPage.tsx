import { useState } from 'react';
import {
  CheckCircle,
  CheckSquare,
  Flame,
  Lightning,
  Play,
  ShieldWarning,
  Square,
} from '@phosphor-icons/react';
import { api, formatBytes, type DryRunResponse, type PackageSummary } from '@/api/client';
import { ConfirmModal } from '@/components/ConfirmModal';

interface FlashPageProps {
  pkg: PackageSummary | null;
  busy: boolean;
  onNotify: (msg: string, level?: 'info' | 'ok' | 'warn' | 'error') => void;
}

const MODES = [
  {
    id: 'normal',
    title: '普通线刷',
    badge: '当前槽 · 不重建逻辑分区',
    desc: '常规同版本重刷或正常升级/降级，直接覆盖逻辑分区。',
  },
  {
    id: 'strong',
    title: '强力线刷',
    badge: '当前槽 · 重建逻辑分区 + 清快照',
    desc: '自动清理 Virtual A/B 挂起快照与 -cow，解决 super 扩容失败。',
  },
  {
    id: 'relock',
    title: '回锁线刷',
    badge: '另一槽 · 重建逻辑分区',
    desc: '刷入非当前槽并重建逻辑分区，用于 BL 回锁前将双槽洗回原厂。',
  },
  {
    id: 'fbd_only',
    title: '仅 FastbootD 救砖',
    badge: '仅 FBD · 绝不碰 BL 侧',
    desc: '进不了 Bootloader、只剩 FastbootD 时，仅重建并刷写 super 逻辑分区。',
  },
];

export function FlashPage({ pkg, busy, onNotify }: FlashPageProps) {
  const [mode, setMode] = useState('normal');
  const [wipe, setWipe] = useState(false);
  const [dryRun, setDryRun] = useState<DryRunResponse | null>(null);
  const [loadingDry, setLoadingDry] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const handleDryRun = async () => {
    setLoadingDry(true);
    try {
      const res = await api.dryRunFlash(mode);
      setDryRun(res);
      onNotify(`预演完成（${res.mode_label}），未写入任何设备数据。`, 'ok');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '预演失败', 'error');
    } finally {
      setLoadingDry(false);
    }
  };

  const handleExecuteFlash = async () => {
    setConfirmOpen(false);
    try {
      await api.executeFlash({ mode, wipe, confirmed: true });
      onNotify('线刷任务已启动，请关注右侧实时日志，过程中切勿断开数据线。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '线刷启动被拦截', 'error');
    }
  };

  const arbBlocked = Boolean(dryRun?.arb.blocks);
  const deviceBlocked = Boolean(dryRun?.device_blocked);
  const canFlash = Boolean(pkg?.unpacked) && !busy && !arbBlocked && !deviceBlocked;
  const activeMode = MODES.find((m) => m.id === mode) ?? MODES[0];

  return (
    <div className="space-y-5">
      {/* 自适应主从双栏：左 5 列模式与清理选项，右 7 列预演控制与详情报告 */}
      <div className="grid items-start gap-5 xl:grid-cols-12">
        {/* 左 5 列：四档模式与 fastboot -w 开关 */}
        <div className="space-y-4 xl:col-span-5">
          <section className="surface-card rounded-2xl border border-border-subtle p-5">
            <div className="mb-3.5">
              <h1 className="text-base font-semibold text-text-primary">选择线刷模式</h1>
              <p className="mt-0.5 text-xs text-text-secondary">
                两阶段刷写（Fastboot 物理分区 → FastbootD 逻辑分区），刷完绝不自动重启。
              </p>
            </div>

            <div className="space-y-2.5" role="radiogroup" aria-label="一加线刷模式">
              {MODES.map((m) => {
                const selected = mode === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setMode(m.id)}
                    className={`w-full rounded-xl border p-3.5 text-left transition-colors ${
                      selected
                        ? 'border-brand/70 bg-brand/8'
                        : 'border-border-subtle bg-canvas/60 hover:border-border-strong hover:bg-surface-elevated'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={`flex h-4 w-4 items-center justify-center rounded-full border ${
                            selected ? 'border-brand bg-brand' : 'border-border-strong'
                          }`}
                        >
                          {selected && <span className="h-1.5 w-1.5 rounded-full bg-white" />}
                        </span>
                        <span className="text-sm font-semibold text-text-primary">{m.title}</span>
                      </div>
                      <span
                        className={`rounded-md px-2 py-0.5 text-xs font-medium ${
                          selected
                            ? 'bg-brand/15 text-text-primary'
                            : 'bg-surface-elevated text-text-secondary'
                        }`}
                      >
                        {m.badge}
                      </span>
                    </div>
                    <p className="mt-1.5 pl-6 text-xs leading-relaxed text-text-secondary">{m.desc}</p>
                  </button>
                );
              })}
            </div>
          </section>

          <section className="surface-card rounded-2xl border border-border-subtle p-5">
            <button
              type="button"
              role="checkbox"
              aria-checked={wipe}
              onClick={() => setWipe((w) => !w)}
              className="flex w-full items-start gap-3 text-left"
            >
              {wipe ? (
                <CheckSquare size={20} weight="fill" className="mt-0.5 shrink-0 text-warn" />
              ) : (
                <Square size={20} className="mt-0.5 shrink-0 text-text-muted" />
              )}
              <div>
                <div className="text-sm font-medium text-text-primary">
                  刷完后清空用户数据（<code className="font-mono text-xs text-warn">fastboot -w</code>）
                </div>
                <p className="mt-1 text-xs leading-relaxed text-text-secondary">
                  跨版本降级或救砖时必须勾选（否则 FBE 加密不兼容会卡开机）；同版本重刷或正常升级保持关闭即可。
                </p>
              </div>
            </button>
          </section>
        </div>

        {/* 右 7 列：常驻执行控制卡 + 预演详情报告 */}
        <div className="space-y-4 xl:sticky xl:top-0 xl:col-span-7">
          <section className="surface-card rounded-2xl border border-border-subtle p-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-text-primary">
                    当前方案：{activeMode.title}
                  </span>
                  <span className="rounded-md bg-surface-elevated px-2 py-0.5 text-xs text-text-secondary">
                    {wipe ? '清空数据' : '保留数据'}
                  </span>
                </div>
                <div className="mt-1 truncate font-mono text-xs text-text-muted">
                  {pkg
                    ? `${pkg.name}${pkg.unpacked ? `（已解包 ${pkg.unpacked_count} 镜像）` : '（尚未解包）'}`
                    : '尚未选择 ROM 包，请先前往「ROM 分析解包」'}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={handleDryRun}
                  disabled={loadingDry || !pkg}
                  className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 text-xs font-semibold text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-45"
                >
                  <Play size={14} weight="fill" aria-hidden="true" />
                  {loadingDry ? '预演中...' : '生成预演报告 (只读)'}
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmOpen(true)}
                  disabled={!canFlash}
                  className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-brand px-4 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Lightning size={15} weight="bold" aria-hidden="true" />
                  执行线刷
                </button>
              </div>
            </div>
          </section>

          {!dryRun ? (
            <div className="surface-card flex flex-col items-center justify-center rounded-2xl border border-dashed border-border-strong px-6 py-12 text-center">
              <CheckCircle size={32} weight="duotone" className="mb-2.5 text-text-muted" aria-hidden="true" />
              <div className="text-sm font-semibold text-text-primary">建议刷前先点击「生成预演报告」</div>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-text-secondary">
                预演为纯只读校验：自动核对机型代号一致性、ARB 熔断风险、镜像完整度以及两阶段待刷分区体积。
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {dryRun.device_blocked && (
                <div className="flex items-start gap-3 rounded-2xl border border-danger bg-danger/15 p-4 text-sm text-danger-ink">
                  <ShieldWarning size={24} weight="fill" className="mt-0.5 shrink-0 text-danger" />
                  <div className="space-y-1">
                    <div className="font-bold">型号不匹配：已硬阻止刷入当前设备</div>
                    {dryRun.device_match
                      .filter((m) => m.severity === '阻止')
                      .map((m, idx) => (
                        <p key={idx} className="text-xs font-medium">
                          · {m.message}
                        </p>
                      ))}
                  </div>
                </div>
              )}

              {dryRun.arb.blocks && (
                <div className="flex items-start gap-3 rounded-2xl border border-danger bg-danger/15 p-4 text-sm text-danger-ink">
                  <ShieldWarning size={22} weight="duotone" className="mt-0.5 shrink-0 text-danger" />
                  <div>
                    <div className="font-bold text-danger">ARB 熔断保护已拦截刷写</div>
                    <p className="mt-1 text-xs">{dryRun.arb.message}</p>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="surface-card rounded-xl border border-border-subtle p-3.5">
                  <div className="text-xs text-text-muted">阶段一 Fastboot</div>
                  <div className="tabular-nums mt-1 font-mono text-base font-bold text-text-primary">
                    {dryRun.plan.summary.fastboot_ops} 分区
                  </div>
                </div>
                <div className="surface-card rounded-xl border border-border-subtle p-3.5">
                  <div className="text-xs text-text-muted">阶段二 FastbootD</div>
                  <div className="tabular-nums mt-1 font-mono text-base font-bold text-info">
                    {dryRun.plan.summary.fastbootd_ops} 逻辑
                  </div>
                </div>
                <div className="surface-card rounded-xl border border-border-subtle p-3.5">
                  <div className="text-xs text-text-muted">写入体积</div>
                  <div className="tabular-nums mt-1 font-mono text-base font-bold text-text-primary">
                    {formatBytes(dryRun.plan.summary.total_bytes)}
                  </div>
                </div>
                <div className="surface-card rounded-xl border border-border-subtle p-3.5">
                  <div className="text-xs text-text-muted">跳过保护分区</div>
                  <div className="tabular-nums mt-1 font-mono text-base font-bold text-ok">
                    {dryRun.plan.summary.blocked_ops} 个
                  </div>
                </div>
              </div>

              <div className="surface-card rounded-2xl border border-border-subtle p-5">
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-text-primary">
                  <Flame size={16} className="text-brand" aria-hidden="true" />
                  <span>预演详情报告（{dryRun.mode_label}）</span>
                </div>
                <pre className="max-h-80 overflow-auto rounded-xl bg-canvas p-4 font-mono text-xs leading-relaxed text-text-secondary">
                  {dryRun.report}
                </pre>
              </div>
            </div>
          )}
        </div>
      </div>

      <ConfirmModal
        open={confirmOpen}
        title={`确认执行：${activeMode.title}`}
        description="将直接向已连接的一加设备写入分区镜像，请再次核对关键条件"
        bullets={[
          `ROM 包：${pkg?.name ?? '-'}`,
          `数据清理：${wipe ? '将执行 fastboot -w 清空全部用户数据' : '保留 userdata，不清空用户数据'}`,
          '刷写过程中严禁拔掉数据线，保持电量充足；完成后不会自动重启设备',
        ]}
        confirmWord="FLASH"
        confirmLabel="确认开始线刷"
        onCancel={() => setConfirmOpen(false)}
        onConfirm={handleExecuteFlash}
      />
    </div>
  );
}
