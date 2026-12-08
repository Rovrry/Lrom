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
      ? 'border-danger bg-danger/12'
      : arbRes?.arb.risk === 'safe'
        ? 'border-ok/45 bg-ok/8'
        : 'border-warn/45 bg-warn/8';

  return (
    <div className="grid items-start gap-5 xl:grid-cols-12">
      {/* 左 7 列：ARB / 9008 离线交叉预检 + 结果 */}
      <div className="space-y-4 xl:col-span-7">
        <section className="surface-card rounded-2xl border border-border-subtle p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h1 className="flex items-center gap-2 text-base font-semibold text-text-primary">
                <ShieldWarning size={18} weight="duotone" className="text-brand" aria-hidden="true" />
                <span>ARB / 9008 离线交叉预检</span>
              </h1>
              <p className="mt-0.5 text-xs text-text-secondary">
                同步 2026-12 一加社区实测 ARB 表（OnePlus 16 / 15 / 13 / 12 / Ace / Pad 全系）
              </p>
            </div>
            <span className="text-xs text-text-muted">留空自动读取当前设备与 ROM 包</span>
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-text-secondary">一加型号代码</label>
              <input
                type="text"
                value={modelCode}
                onChange={(e) => setModelCode(e.target.value)}
                placeholder="如 PJZ110 / PLK110"
                className="h-9 w-full rounded-xl border border-border-strong bg-canvas px-3 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-text-secondary">设备当前版本号</label>
              <input
                type="text"
                value={devVer}
                onChange={(e) => setDevVer(e.target.value)}
                placeholder="如 16.0.5.1201"
                className="h-9 w-full rounded-xl border border-border-strong bg-canvas px-3 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-text-secondary">目标 ROM 包版本号</label>
              <input
                type="text"
                value={pkgVer}
                onChange={(e) => setPkgVer(e.target.value)}
                placeholder="如 16.0.3.501"
                className="h-9 w-full rounded-xl border border-border-strong bg-canvas px-3 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
              />
            </div>
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              onClick={handleCheck}
              disabled={checking}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-brand px-4 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:opacity-50"
            >
              <ShieldCheck size={15} weight="bold" aria-hidden="true" />
              {checking ? '校验中...' : '立即核对 ARB / 9008'}
            </button>
          </div>
        </section>

        {arbRes ? (
          <section className={`space-y-3 rounded-2xl border p-5 ${arbStyle}`}>
            <div className="flex items-start gap-3">
              {arbRes.arb.risk === 'block' ? (
                <WarningOctagon size={24} weight="fill" className="shrink-0 text-danger" />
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
                  <ul className="mt-2 space-y-1 font-mono text-xs text-text-secondary">
                    {arbRes.arb.details.map((d, i) => (
                      <li key={i}>· {d}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            <div className="border-t border-border-subtle pt-3 text-xs text-text-secondary">
              <span className="font-semibold text-text-primary">9008 免授权提示：</span>
              {arbRes.edl.message}
            </div>

            {arbRes.xbl_config && (
              <div className="rounded-xl bg-canvas/85 px-3.5 py-2 font-mono text-xs text-info">
                已解包 xbl_config.img 二进制实测：ARB = {arbRes.xbl_config.arb} (v{arbRes.xbl_config.major}.{arbRes.xbl_config.minor})
              </div>
            )}
          </section>
        ) : (
          <div className="surface-card rounded-2xl border border-dashed border-border-strong p-6 text-center text-xs text-text-secondary">
            输入型号与版本号，或直接点击「立即核对 ARB / 9008」自动读取当前设备与 ROM 包进行防熔断预检。
          </div>
        )}
      </div>

      {/* 右 5 列：常驻设备分区全量备份卡 */}
      <section className="surface-card rounded-2xl border border-border-subtle p-5 xl:sticky xl:top-0 xl:col-span-5">
        <div className="flex items-center gap-2 text-base font-semibold text-text-primary">
          <Database size={18} weight="duotone" className="text-ok" aria-hidden="true" />
          <span>设备分区全量备份</span>
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-text-secondary">
          通过 <code className="font-mono text-text-primary">adb + root</code> 备份本机不可再生分区（含{' '}
          <code className="font-mono text-text-primary">ocdt / engineering_cdt / persist / modemst / oplusstanvbk</code>）并自动生成 SHA-256 校验清单。
        </p>

        <label className="mt-4 flex items-start gap-2.5 rounded-xl border border-border-subtle bg-canvas p-3 text-xs text-text-secondary">
          <input
            type="checkbox"
            checked={includeSuper}
            onChange={(e) => setIncludeSuper(e.target.checked)}
            className="mt-0.5 accent-brand"
          />
          <span>同时回读 super 分区（体积较大，约 10–16 GB，常规防砖备份可不勾选）</span>
        </label>

        <div className="mt-4 rounded-xl border border-border-subtle bg-canvas p-3 text-xs">
          <div className="font-medium text-text-secondary">备份保存目录（卸载永久保护）</div>
          <div
            className={`mt-1 truncate font-mono ${paths?.configured ? 'text-text-muted' : 'font-sans font-medium text-warn'}`}
            title={paths?.backups_dir}
          >
            {paths?.configured ? paths.backups_dir : '尚未设置自定义数据目录'}
          </div>
          <div className="mt-2.5 flex items-center gap-2">
            <button
              type="button"
              onClick={onPickDataDir}
              className="inline-flex h-8 items-center gap-1 rounded-lg border border-border-strong bg-surface-elevated px-2.5 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
            >
              <FolderOpen size={13} aria-hidden="true" />
              {paths?.configured ? '更改目录' : '选择目录'}
            </button>
            {paths?.configured && (
              <button
                type="button"
                onClick={() => onOpenFolder(paths.backups_dir)}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-border-subtle bg-surface px-2.5 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              >
                <ArrowSquareOut size={13} aria-hidden="true" />
                打开目录
              </button>
            )}
          </div>
        </div>

        <button
          type="button"
          onClick={handleBackup}
          disabled={busy || !paths?.configured}
          className="mt-4 inline-flex h-10 w-full items-center justify-center gap-1.5 rounded-xl border border-ok/40 bg-ok/15 px-4 text-xs font-semibold text-ok transition-colors hover:bg-ok/25 disabled:cursor-not-allowed disabled:opacity-45"
        >
          <Database size={15} weight="bold" aria-hidden="true" />
          {paths?.configured ? '开始备份分区（adb + root）' : '请先选择数据目录'}
        </button>
      </section>
    </div>
  );
}
