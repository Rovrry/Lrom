import { useState } from 'react';
import {
  ArrowSquareOut,
  CheckCircle,
  Database,
  FolderOpen,
  ShieldCheck,
  ShieldWarning,
  WarningOctagon,
} from '@phosphor-icons/react';
import {
  api,
  type ArbCheckResponse,
  type DataPaths,
  type DeviceState,
  type PackageSummary,
} from '@/api/client';

interface SafetyPageProps {
  device: DeviceState;
  pkg: PackageSummary | null;
  paths: DataPaths | null;
  busy: boolean;
  onPickDataDir: () => void;
  onOpenFolder: (path?: string) => void;
  onNotify: (msg: string, level?: 'info' | 'ok' | 'warn' | 'error') => void;
}

export function SafetyPage({
  device,
  pkg,
  paths,
  busy,
  onPickDataDir,
  onOpenFolder,
  onNotify,
}: SafetyPageProps) {
  const [modelCode, setModelCode] = useState(device.model || pkg?.product_name || '');
  const [devVer, setDevVer] = useState(device.build_id || '');
  const [pkgVer, setPkgVer] = useState(pkg?.version_name || '');
  const [arbRes, setArbRes] = useState<ArbCheckResponse | null>(null);
  const [checking, setChecking] = useState(false);
  const [includeSuper, setIncludeSuper] = useState(false);

  const handleCheck = async () => {
    setChecking(true);
    try {
      const payload: Record<string, string> = {};
      if (modelCode.trim()) payload.model_code = modelCode.trim();
      if (devVer.trim()) payload.device_version = devVer.trim();
      if (pkgVer.trim()) payload.package_version = pkgVer.trim();
      const res = await api.checkArb(payload);
      setArbRes(res);
      onNotify(`ARB 检测完成：${res.arb.risk.toUpperCase()}`, res.arb.blocks ? 'error' : 'ok');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'ARB 检测失败', 'error');
    } finally {
      setChecking(false);
    }
  };

  const handleBackup = async () => {
    try {
      await api.startBackup(includeSuper);
      onNotify('已启动设备分区备份任务（需设备已授权 adb + root）。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '启动备份失败', 'error');
    }
  };

  const arbStyle =
    arbRes?.arb.risk === 'block'
      ? 'border-danger bg-danger/10'
      : arbRes?.arb.risk === 'safe'
        ? 'border-ok/40 bg-ok/5'
        : 'border-warn/40 bg-warn/5';

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">ARB 防降级熔断与关键分区备份</h1>
        <p className="mt-1 text-sm text-text-secondary">
          同步 2026-12 一加多源社区实测 ARB 表（OnePlus 16 / 15 / 13 / 12 / Ace / Pad 全系），刷前拦截降级熔断黑砖并备份不可再生分区。
        </p>
      </div>

      {/* ARB / 9008 离线预检表单 */}
      <div className="rounded-2xl border border-border-subtle bg-surface p-5">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
            <ShieldWarning size={18} weight="duotone" className="text-brand" aria-hidden="true" />
            <span>ARB / 9008 离线交叉预检</span>
          </div>
          <span className="text-xs text-text-muted">留空时自动读取当前设备与 ROM 包信息</span>
        </div>

        <div className="grid gap-3 md:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs text-text-secondary">一加型号代码</label>
            <input
              type="text"
              value={modelCode}
              onChange={(e) => setModelCode(e.target.value)}
              placeholder="如 PJZ110 / PLK110 / OPD2404"
              className="w-full rounded-xl border border-border-strong bg-canvas px-3 py-2 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-text-secondary">设备当前版本号</label>
            <input
              type="text"
              value={devVer}
              onChange={(e) => setDevVer(e.target.value)}
              placeholder="如 16.0.5.1201"
              className="w-full rounded-xl border border-border-strong bg-canvas px-3 py-2 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-text-secondary">目标 ROM 包版本号</label>
            <input
              type="text"
              value={pkgVer}
              onChange={(e) => setPkgVer(e.target.value)}
              placeholder="如 16.0.3.501"
              className="w-full rounded-xl border border-border-strong bg-canvas px-3 py-2 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
            />
          </div>
        </div>

        <div className="mt-4 flex justify-end">
          <button
            type="button"
            onClick={handleCheck}
            disabled={checking}
            className="inline-flex items-center gap-1.5 rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:opacity-50"
          >
            <ShieldCheck size={15} weight="bold" aria-hidden="true" />
            {checking ? '校验中...' : '立即核对 ARB / 9008'}
          </button>
        </div>
      </div>

      {/* ARB 结果卡 */}
      {arbRes && (
        <div className={`space-y-3 rounded-2xl border p-5 ${arbStyle}`}>
          <div className="flex items-start gap-3">
            {arbRes.arb.risk === 'block' ? (
              <WarningOctagon size={24} weight="duotone" className="shrink-0 text-danger" />
            ) : (
              <CheckCircle
                size={24}
                weight="duotone"
                className={arbRes.arb.risk === 'safe' ? 'shrink-0 text-ok' : 'shrink-0 text-warn'}
              />
            )}
            <div className="min-w-0 flex-1">
              <div className="text-sm font-bold text-text-primary">
                ARB 结论：{arbRes.arb.risk.toUpperCase()}
              </div>
              <p className="mt-1 text-xs leading-relaxed text-text-primary">{arbRes.arb.message}</p>
              {arbRes.arb.details.length > 0 && (
                <ul className="mt-2 space-y-1 font-mono text-[11px] text-text-secondary">
                  {arbRes.arb.details.map((d, i) => (
                    <li key={i}>· {d}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <div className="border-t border-border-subtle/70 pt-3 text-xs text-text-secondary">
            <span className="font-semibold text-text-primary">9008 免授权提示：</span>
            {arbRes.edl.message}
          </div>

          {arbRes.xbl_config && (
            <div className="rounded-xl bg-canvas/80 px-3.5 py-2 font-mono text-xs text-info">
              已解包 xbl_config.img 二进制实测：ARB = {arbRes.xbl_config.arb} (v{arbRes.xbl_config.major}.{arbRes.xbl_config.minor})
            </div>
          )}
        </div>
      )}

      {/* 关键分区备份 */}
      <div className="rounded-2xl border border-border-subtle bg-surface p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-xl">
            <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
              <Database size={18} weight="duotone" className="text-ok" aria-hidden="true" />
              <span>设备分区全量备份（adb + root）</span>
            </div>
            <p className="mt-1 text-xs leading-relaxed text-text-secondary">
              备份本机独有的不可再生分区（含 <code className="font-mono text-text-primary">ocdt / engineering_cdt / persist / modemst / oplusstanvbk</code>）并自动生成 SHA-256 校验清单。
            </p>
            <label className="mt-3 inline-flex items-center gap-2 text-xs text-text-secondary">
              <input
                type="checkbox"
                checked={includeSuper}
                onChange={(e) => setIncludeSuper(e.target.checked)}
                className="accent-brand"
              />
              <span>同时回读 super 分区（体积较大，约 10–16 GB）</span>
            </label>
          </div>
          <button
            type="button"
            onClick={handleBackup}
            disabled={busy || !paths?.configured}
            className="inline-flex items-center gap-1.5 rounded-xl bg-ok px-4 py-2.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-45"
          >
            <Database size={15} weight="bold" aria-hidden="true" />
            {paths?.configured ? '开始备份分区' : '请先选择数据目录'}
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle/70 pt-3 text-xs">
          <span className={paths?.configured ? 'font-mono text-text-muted' : 'font-medium text-warn'}>
            {paths?.configured
              ? `分区备份保存目录：${paths.backups_dir}`
              : '未设置自定义数据目录：请先选择目录后再执行备份'}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onPickDataDir}
              className="inline-flex items-center gap-1 rounded-lg border border-border-strong bg-surface-elevated px-2.5 py-1 text-[11px] font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
            >
              <FolderOpen size={13} aria-hidden="true" />
              {paths?.configured ? '更改目录' : '选择目录'}
            </button>
            {paths?.configured && (
              <button
                type="button"
                onClick={() => onOpenFolder(paths.backups_dir)}
                className="inline-flex items-center gap-1 rounded-lg border border-border-subtle bg-canvas px-2.5 py-1 text-[11px] font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              >
                <ArrowSquareOut size={13} aria-hidden="true" />
                打开目录
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
