import { useState } from 'react';
import {
  ArrowSquareOut,
  CheckCircle,
  FileZip,
  FolderOpen,
  MagnifyingGlass,
  Package,
  WarningOctagon,
} from '@phosphor-icons/react';
import {
  api,
  formatBytes,
  type DataPaths,
  type InspectResponse,
  type PackageSummary,
} from '@/api/client';

interface PackagePageProps {
  pkg: PackageSummary | null;
  paths: DataPaths | null;
  busy: boolean;
  onRefreshState: () => void;
  onPickDataDir: () => void;
  onOpenFolder: (path?: string) => void;
  onNotify: (msg: string, level?: 'info' | 'ok' | 'warn' | 'error') => void;
}

export function PackagePage({
  pkg,
  paths,
  busy,
  onRefreshState,
  onPickDataDir,
  onOpenFolder,
  onNotify,
}: PackagePageProps) {
  const [pathInput, setPathInput] = useState(pkg?.path ?? '');
  const [inspecting, setInspecting] = useState(false);
  const [result, setResult] = useState<InspectResponse | null>(null);

  const handleBrowse = async () => {
    try {
      const { path } = await api.openRomDialog();
      if (path) {
        setPathInput(path);
        await runInspect(path);
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '打开文件选择器失败', 'warn');
    }
  };

  const runInspect = async (targetPath = pathInput) => {
    if (!targetPath.trim()) {
      onNotify('请先选择或输入一加全量 ROM ZIP 路径', 'warn');
      return;
    }
    setInspecting(true);
    try {
      const data = await api.inspectRom(targetPath);
      setResult(data);
      onRefreshState();
      onNotify(
        `ROM 分析完成：${data.verdict}`,
        data.device_blocked ? 'error' : data.flashable ? 'ok' : 'warn'
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '分析失败', 'error');
    } finally {
      setInspecting(false);
    }
  };

  const handleUnpack = async () => {
    const target = pathInput.trim() || pkg?.path || '';
    if (!target) {
      onNotify('请先选择一加全量 ROM 包', 'warn');
      return;
    }
    try {
      await api.startUnpack(target, true);
      onNotify('已启动后台解包任务，可在底部日志实时查看进度。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '启动解包失败', 'error');
    }
  };

  const maxPartSize = result?.partitions.reduce((m, p) => Math.max(m, p.size_bytes), 1) ?? 1;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">ROM 全量包分析与解包</h1>
        <p className="mt-1 text-sm text-text-secondary">
          解析 payload.bin manifest 结构，自动识别并拦截增量 OTA 包，流式解包所有分区镜像并校验 SHA-256。
        </p>
      </div>

      {/* 选包输入栏 */}
      <div className="rounded-2xl border border-border-subtle bg-surface p-5">
        <label className="mb-2 block text-xs font-medium text-text-secondary">
          一加全量 OTA 包路径（.zip）
        </label>
        <div className="flex flex-wrap gap-2.5">
          <div className="relative min-w-[260px] flex-1">
            <FileZip
              size={17}
              className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-text-muted"
              aria-hidden="true"
            />
            <input
              type="text"
              value={pathInput}
              onChange={(e) => setPathInput(e.target.value)}
              placeholder="/home/.../Downloads/PJZ110_16.0.5.1201_CN01.zip"
              className="w-full rounded-xl border border-border-strong bg-canvas py-2.5 pr-3.5 pl-10 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={handleBrowse}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 py-2.5 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover"
          >
            <FolderOpen size={15} aria-hidden="true" />
            选择文件
          </button>
          <button
            type="button"
            onClick={() => runInspect()}
            disabled={inspecting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-info px-4 py-2.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            <MagnifyingGlass size={15} weight="bold" aria-hidden="true" />
            {inspecting ? '分析中...' : '分析 ROM 包'}
          </button>
          <button
            type="button"
            onClick={handleUnpack}
            disabled={busy || !paths?.configured || (result !== null && !result.package_flashable)}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-45 ${
              result?.device_blocked
                ? 'border border-border-strong bg-surface-elevated text-text-secondary hover:bg-surface-hover hover:text-text-primary'
                : 'bg-brand text-white hover:bg-brand-hover'
            }`}
          >
            <Package size={15} weight="bold" aria-hidden="true" />
            {!paths?.configured
              ? '请先选择数据目录'
              : result?.device_blocked
                ? '仅解包（禁止刷本机）'
                : '开始解包'}
          </button>
        </div>
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className={paths?.configured ? 'font-mono text-text-muted' : 'font-medium text-warn'}>
            {paths?.configured
              ? `解包输出目录：${paths.work_dir}`
              : '未设置自定义数据目录：请先在上方或右侧选择目录后再解包'}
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
                onClick={() => onOpenFolder(paths.work_dir)}
                className="inline-flex items-center gap-1 rounded-lg border border-border-subtle bg-canvas px-2.5 py-1 text-[11px] font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              >
                <ArrowSquareOut size={13} aria-hidden="true" />
                打开目录
              </button>
            )}
          </div>
        </div>
      </div>

      {/* 分析结果卡片 */}
      {result && (
        <>
          <div
            className={`rounded-2xl border p-5 ${
              result.flashable
                ? 'border-ok/40 bg-ok/5'
                : 'border-danger bg-danger/15 shadow-lg shadow-danger/10'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                {result.flashable ? (
                  <CheckCircle size={24} weight="duotone" className="text-ok" aria-hidden="true" />
                ) : (
                  <WarningOctagon
                    size={26}
                    weight="fill"
                    className="text-danger"
                    aria-hidden="true"
                  />
                )}
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`text-base font-bold ${
                        result.flashable ? 'text-text-primary' : 'text-danger-ink'
                      }`}
                    >
                      结论：{result.verdict}
                    </span>
                    {result.device_blocked && (
                      <span className="rounded-md bg-danger px-2 py-0.5 text-xs font-bold text-white">
                        严禁刷入当前设备
                      </span>
                    )}
                  </div>
                  {result.package && (
                    <div className="mt-0.5 font-mono text-xs text-text-secondary">
                      {result.package.product_name || '-'} ({result.package.pre_device || '-'}) ·{' '}
                      {result.package.version_name || '-'} · Android {result.package.android_version || '-'}
                    </div>
                  )}
                  {result.device_blocked && result.package_flashable && (
                    <p className="mt-1 text-xs text-danger-ink">
                      提示：该 ROM 包结构完整，但目标机型与当前已连接设备不一致，线刷已被硬拦截。
                    </p>
                  )}
                </div>
              </div>
              {result.package && (
                <span className="rounded-lg border border-border-subtle bg-surface px-3 py-1 font-mono text-xs text-text-primary">
                  {formatBytes(result.package.size_bytes)} · {result.partitions.length} 分区
                </span>
              )}
            </div>

            {(result.findings.length > 0 || result.device_match.length > 0) && (
              <ul className="mt-4 space-y-2 border-t border-border-subtle/70 pt-3.5 text-xs">
                {[...result.device_match, ...result.findings].map((f, i) => {
                  const isBlocker = f.severity === '阻止';
                  const isDanger = f.severity === '危险';
                  const isWarn = f.severity === '警告';
                  if (isBlocker) {
                    return (
                      <li
                        key={i}
                        className="flex items-start gap-2.5 rounded-xl border border-danger/70 bg-danger/15 px-3 py-2 font-semibold text-danger-ink"
                      >
                        <span className="shrink-0 rounded bg-danger px-1.5 py-0.5 font-mono text-xs font-bold text-white">
                          阻止
                        </span>
                        <span className="leading-relaxed">{f.message}</span>
                      </li>
                    );
                  }
                  if (isDanger || isWarn) {
                    return (
                      <li
                        key={i}
                        className="flex items-start gap-2.5 rounded-xl border border-warn/45 bg-warn/15 px-3 py-2 font-medium text-warn-ink"
                      >
                        <span className="shrink-0 rounded bg-warn px-1.5 py-0.5 font-mono text-xs font-bold text-white">
                          {f.severity}
                        </span>
                        <span className="leading-relaxed">{f.message}</span>
                      </li>
                    );
                  }
                  return (
                    <li key={i} className="flex items-start gap-2 px-1 text-text-secondary">
                      <span className="shrink-0 rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-[10px] text-info">
                        {f.severity}
                      </span>
                      <span className="leading-relaxed">{f.message}</span>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {/* 分区清单表格 */}
          {result.partitions.length > 0 && (
            <div className="overflow-hidden rounded-2xl border border-border-subtle bg-surface">
              <div className="flex items-center justify-between border-b border-border-subtle px-5 py-3">
                <h2 className="text-sm font-semibold text-text-primary">
                  分区清单（共 {result.partitions.length} 个，按体积降序）
                </h2>
                <span className="text-xs text-text-muted">自动区分 Fastboot 物理分区与 FastbootD 逻辑分区</span>
              </div>
              <div className="max-h-[28rem] overflow-y-auto">
                <table className="w-full text-left text-sm">
                  <thead className="sticky top-0 bg-surface-elevated text-xs uppercase tracking-wider text-text-muted">
                    <tr>
                      <th className="px-5 py-3">分区名</th>
                      <th className="px-3 py-3">阶段</th>
                      <th className="px-3 py-3">风险</th>
                      <th className="px-3 py-3 text-right">体积</th>
                      <th className="px-5 py-3">占比与压缩类型</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle/70">
                    {result.partitions.map((p) => {
                      const pct = Math.max(2, Math.round((p.size_bytes / maxPartSize) * 100));
                      const riskBadge =
                        p.risk === 'blocked'
                          ? 'bg-danger/20 text-danger'
                          : p.risk === 'danger'
                            ? 'bg-warn/20 text-warn'
                            : p.risk === 'warn'
                              ? 'bg-amber-500/15 text-amber-300'
                              : 'bg-surface-elevated text-text-secondary';
                      return (
                        <tr key={p.name} className="hover:bg-surface-hover/50">
                          <td className="px-5 py-2.5 font-mono font-medium text-text-primary">{p.name}</td>
                          <td className="px-3 py-2.5">
                            <span
                              className={`rounded px-2 py-0.5 font-mono text-xs ${
                                p.phase === 'fastbootd'
                                  ? 'bg-info/15 text-info'
                                  : 'bg-surface-elevated text-text-secondary'
                              }`}
                            >
                              {p.phase}
                            </span>
                          </td>
                          <td className="px-3 py-2.5">
                            <span className={`rounded px-2 py-0.5 text-xs ${riskBadge}`}>
                              {p.risk}
                            </span>
                          </td>
                          <td className="px-3 py-2.5 text-right font-mono text-text-primary">
                            {formatBytes(p.size_bytes)}
                          </td>
                          <td className="px-5 py-2.5">
                            <div className="flex items-center gap-3">
                              <div className="h-2 w-28 overflow-hidden rounded-full bg-canvas">
                                <div
                                  className={`h-full rounded-full ${
                                    p.phase === 'fastbootd' ? 'bg-info' : 'bg-brand/80'
                                  }`}
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                              <span className="truncate font-mono text-xs text-text-muted">
                                {p.op_types.join(', ')}
                              </span>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
