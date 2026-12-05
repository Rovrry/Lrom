import { useState } from 'react';
import {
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
      onNotify('线刷任务已启动，请关注底部实时日志，过程中切勿断开数据线。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '线刷启动被拦截', 'error');
    }
  };

  const arbBlocked = Boolean(dryRun?.arb.blocks);
  const deviceBlocked = Boolean(dryRun?.device_blocked);
  const canFlash = Boolean(pkg?.unpacked) && !busy && !arbBlocked && !deviceBlocked;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">一加线刷与预演检查</h1>
        <p className="mt-1 text-sm text-text-secondary">
          两阶段安全刷写（Fastboot 物理分区 → FastbootD 逻辑分区），刷写完成后绝不自动重启设备。
        </p>
      </div>

      {/* 四档线刷模式选择 */}
      <div className="grid gap-3 md:grid-cols-2">
        {MODES.map((m) => {
          const selected = mode === m.id;
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`rounded-2xl border p-4 text-left transition-all duration-150 ${
                selected
                  ? 'border-brand bg-brand/10 shadow-xs'
                  : 'border-border-subtle bg-surface hover:border-border-strong hover:bg-surface-elevated'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-text-primary">{m.title}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                    selected ? 'bg-brand text-white' : 'bg-surface-elevated text-text-secondary'
                  }`}
                >
                  {m.badge}
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-text-secondary">{m.desc}</p>
            </button>
          );
        })}
      </div>

      {/* 数据清理选项与操作栏 */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border-subtle bg-surface p-5">
        <button
          type="button"
          onClick={() => setWipe((w) => !w)}
          className="flex items-start gap-3 text-left"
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
            <p className="mt-0.5 text-xs text-text-secondary">
              跨版本降级或救砖时必须勾选（否则 FBE 加密不兼容会卡开机）；同版本重刷或正常升级请保持关闭。
            </p>
          </div>
        </button>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleDryRun}
            disabled={loadingDry || !pkg}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 py-2.5 text-xs font-semibold text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-45"
          >
            <Play size={14} weight="fill" aria-hidden="true" />
            {loadingDry ? '预演中...' : '生成预演报告 (只读)'}
          </button>
          <button
            type="button"
            onClick={() => setConfirmOpen(true)}
            disabled={!canFlash}
            className="inline-flex items-center gap-1.5 rounded-xl bg-brand px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-45"
          >
            <Lightning size={15} weight="bold" aria-hidden="true" />
            执行线刷
          </button>
        </div>
      </div>

      {/* 预演结果展示 */}
      {dryRun && (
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

          <div className="grid gap-3 md:grid-cols-4">
            <div className="rounded-xl border border-border-subtle bg-surface p-4">
              <div className="text-xs text-text-muted">阶段一 Fastboot</div>
              <div className="mt-1 font-mono text-lg font-bold text-text-primary">
                {dryRun.plan.summary.fastboot_ops} 分区
              </div>
            </div>
            <div className="rounded-xl border border-border-subtle bg-surface p-4">
              <div className="text-xs text-text-muted">阶段二 FastbootD</div>
              <div className="mt-1 font-mono text-lg font-bold text-info">
                {dryRun.plan.summary.fastbootd_ops} 逻辑分区
              </div>
            </div>
            <div className="rounded-xl border border-border-subtle bg-surface p-4">
              <div className="text-xs text-text-muted">合计写入体积</div>
              <div className="mt-1 font-mono text-lg font-bold text-text-primary">
                {formatBytes(dryRun.plan.summary.total_bytes)}
              </div>
            </div>
            <div className="rounded-xl border border-border-subtle bg-surface p-4">
              <div className="text-xs text-text-muted">自动跳过保护分区</div>
              <div className="mt-1 font-mono text-lg font-bold text-ok">
                {dryRun.plan.summary.blocked_ops} 个
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-border-subtle bg-surface p-5">
            <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-text-primary">
              <Flame size={16} className="text-brand" aria-hidden="true" />
              <span>预演详情报告（{dryRun.mode_label}）</span>
            </div>
            <pre className="overflow-x-auto rounded-xl bg-canvas p-4 font-mono text-xs leading-relaxed text-text-secondary">
              {dryRun.report}
            </pre>
          </div>
        </div>
      )}

      <ConfirmModal
        open={confirmOpen}
        title={`确认执行：${MODES.find((m) => m.id === mode)?.title ?? mode}`}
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
