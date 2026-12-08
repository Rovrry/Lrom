import { useMemo, useState } from 'react';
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
  const [phaseFilter, setPhaseFilter] = useState<'all' | 'fastboot' | 'fastbootd'>('all');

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
      setPhaseFilter('all');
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
      onNotify('已启动后台解包任务，可在右侧日志检查器查看实时进度。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '启动解包失败', 'error');
    }
  };

  const filteredPartitions = useMemo(() => {
    if (!result) return [];
    if (phaseFilter === 'all') return result.partitions;
    return result.partitions.filter((p) => p.phase === phaseFilter);
  }, [result, phaseFilter]);

  const maxPartSize = result?.partitions.reduce((m, p) => Math.max(m, p.size_bytes), 1) ?? 1;

  return (
    <div className="space-y-5">
      {/* 顶部紧凑选包工具条 */}
      <section className="surface-card rounded-2xl border border-border-subtle p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-base font-semibold text-text-primary">全量 OTA 包分析与流式解包</h1>
            <p className="mt-0.5 text-xs text-text-secondary">
              解析 payload.bin manifest 结构，自动拦截增量包并逐分区校验 SHA-256。
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onPickDataDir}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border-subtle bg-surface-elevated px-3 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
            >
              <FolderOpen size={14} aria-hidden="true" />
              {paths?.configured ? '更改目录' : '选择目录'}
            </button>
            {paths?.configured && (
              <button
                type="button"
                onClick={() => onOpenFolder(paths.work_dir)}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border-subtle bg-canvas px-3 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              >
                <ArrowSquareOut size={14} aria-hidden="true" />
                打开目录
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2.5">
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
              aria-label="一加全量 OTA 包路径"
              className="h-10 w-full rounded-xl border border-border-strong bg-canvas pr-3.5 pl-10 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={handleBrowse}
            className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover"
          >
            <FolderOpen size={15} aria-hidden="true" />
            选择文件
          </button>
          <button
            type="button"
            onClick={() => runInspect()}
            disabled={inspecting}
            className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 text-xs font-semibold text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-50"
          >
            <MagnifyingGlass size={15} weight="bold" aria-hidden="true" />
            {inspecting ? '分析中...' : '分析 ROM 包'}
          </button>
          <button
            type="button"
            onClick={handleUnpack}
            disabled={busy || !paths?.configured || (result !== null && !result.package_flashable)}
            className={`inline-flex h-10 items-center gap-1.5 rounded-xl px-4 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-45 ${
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

        <div className="mt-2.5 text-xs">
          <span className={paths?.configured ? 'font-mono text-text-muted' : 'font-medium text-warn'}>
            {paths?.configured
              ? `解包输出目录：${paths.work_dir}`
              : '未设置自定义数据目录：请先在上方或右侧选择目录后再解包'}
          </span>
        </div>
      </section>

      {/* 空状态引导或主从双栏分析结果 */}
      {!result ? (
        <div className="surface-card flex flex-col items-center justify-center rounded-2xl border border-dashed border-border-strong px-6 py-14 text-center">
          <FileZip size={34} weight="duotone" className="mb-3 text-text-muted" aria-hidden="true" />
          <div className="text-sm font-semibold text-text-primary">选择一个一加全量 OTA 压缩包开始分析</div>
          <p className="mt-1 max-w-md text-xs leading-relaxed text-text-secondary">
            分析完全只读，会在秒级内识别包体完整性、目标机型代号、Android 版本及全部物理/逻辑分区列表。
          </p>
        </div>
      ) : (
        <div className="grid items-start gap-5 xl:grid-cols-12">
          {/* 左 5 列：固定结论与硬阻止告警 */}
          <section
            className={`rounded-2xl border p-5 xl:sticky xl:top-0 xl:col-span-5 ${
              result.flashable
                ? 'surface-card border-ok/45'
                : 'border-danger bg-danger/14 shadow-lg shadow-danger/10'
            }`}
          >
            <div className="flex items-start gap-3">
              {result.flashable ? (
                <CheckCircle size={24} weight="duotone" className="mt-0.5 shrink-0 text-ok" aria-hidden="true" />
              ) : (
                <WarningOctagon
                  size={26}
                  weight="fill"
                  className="mt-0.5 shrink-0 text-danger"
                  aria-hidden="true"
                />
              )}
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2
                    className={`text-base font-bold ${
                      result.flashable ? 'text-text-primary' : 'text-danger-ink'
                    }`}
                  >
                    结论：{result.verdict}
                  </h2>
                  {result.device_blocked && (
                    <span className="rounded-md bg-danger px-2 py-0.5 text-xs font-bold text-white">
                      严禁刷入当前设备
                    </span>
                  )}
                </div>

                {result.device_blocked && result.package_flashable && (
                  <p className="mt-1.5 text-xs leading-relaxed text-danger-ink">
                    包体结构完整，但目标机型与已连接设备不一致，线刷已被硬拦截。
                  </p>
                )}
              </div>
            </div>

            {result.package && (
              <dl className="mt-4 grid grid-cols-2 gap-3 rounded-xl border border-border-subtle bg-canvas/75 p-3.5 text-xs">
                <div>
                  <dt className="text-text-muted">包目标机型</dt>
                  <dd className="mt-0.5 font-mono font-semibold text-text-primary">
                    {result.package.product_name || '-'} ({result.package.pre_device || '-'})
                  </dd>
                </div>
                <div>
                  <dt className="text-text-muted">体积 / 分区数</dt>
                  <dd className="tabular-nums mt-0.5 font-mono font-semibold text-text-primary">
                    {formatBytes(result.package.size_bytes)} · {result.partitions.length} 分区
                  </dd>
                </div>
                <div className="col-span-2">
                  <dt className="text-text-muted">版本信息</dt>
                  <dd className="mt-0.5 truncate font-mono text-text-secondary" title={result.package.version_name}>
                    {result.package.version_name || '-'} · Android {result.package.android_version || '-'}
                  </dd>
                </div>
              </dl>
            )}

            {(result.findings.length > 0 || result.device_match.length > 0) && (
              <ul className="mt-4 space-y-2 border-t border-border-subtle pt-4 text-xs">
                {[...result.device_match, ...result.findings].map((f, i) => {
                  const isBlocker = f.severity === '阻止';
                  const isDanger = f.severity === '危险';
                  const isWarn = f.severity === '警告';
                  if (isBlocker) {
                    return (
                      <li
                        key={i}
                        className="flex items-start gap-2.5 rounded-xl border border-danger/70 bg-danger/18 px-3 py-2 font-semibold text-danger-ink"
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
                        <span className="shrink-0 rounded bg-warn px-1.5 py-0.5 font-mono text-xs font-bold text-black">
                          {f.severity}
                        </span>
                        <span className="leading-relaxed">{f.message}</span>
                      </li>
                    );
                  }
                  return (
                    <li key={i} className="flex items-start gap-2 px-0.5 text-text-secondary">
                      <span className="shrink-0 rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-xs text-info">
                        {f.severity}
                      </span>
                      <span className="leading-relaxed">{f.message}</span>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          {/* 右 7 列：带阶段筛选的可滚动分区清单表 */}
          {result.partitions.length > 0 && (
            <section className="surface-card overflow-hidden rounded-2xl border border-border-subtle xl:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle px-5 py-3">
                <h2 className="text-sm font-semibold text-text-primary">
                  分区清单（{filteredPartitions.length} / {result.partitions.length}）
                </h2>
                <div
                  className="inline-flex rounded-lg border border-border-subtle bg-canvas p-0.5 text-xs"
                  role="tablist"
                  aria-label="筛选分区阶段"
                >
                  {(
                    [
                      ['all', '全部'],
                      ['fastboot', 'Fastboot'],
                      ['fastbootd', 'FastbootD'],
                    ] as const
                  ).map(([val, label]) => (
                    <button
                      key={val}
                      type="button"
                      role="tab"
                      aria-selected={phaseFilter === val}
                      onClick={() => setPhaseFilter(val)}
                      className={`h-7 rounded-md px-2.5 font-medium transition-colors ${
                        phaseFilter === val
                          ? 'bg-surface-elevated text-text-primary'
                          : 'text-text-muted hover:text-text-primary'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="max-h-[34rem] overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 z-10 border-b border-border-subtle bg-surface-elevated text-text-secondary">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">分区名</th>
                      <th className="px-3 py-2.5 font-semibold">阶段</th>
                      <th className="px-3 py-2.5 font-semibold">风险</th>
                      <th className="px-3 py-2.5 text-right font-semibold">体积</th>
                      <th className="px-4 py-2.5 font-semibold">占比与压缩</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle/70 font-mono">
                    {filteredPartitions.map((p) => {
                      const pct = Math.max(2, Math.round((p.size_bytes / maxPartSize) * 100));
                      const riskCls =
                        p.risk === 'blocked'
                          ? 'bg-danger/15 text-danger'
                          : p.risk === 'warn'
                            ? 'bg-warn/15 text-warn'
                            : 'bg-surface-elevated text-text-secondary';
                      return (
                        <tr key={p.name} className="transition-colors hover:bg-surface-hover/50">
                          <td className="px-4 py-2.5 font-semibold text-text-primary">{p.name}</td>
                          <td className="px-3 py-2.5">
                            <span
                              className={`rounded-md px-2 py-0.5 text-xs ${
                                p.phase === 'fastbootd'
                                  ? 'bg-info/15 text-info'
                                  : 'bg-surface-elevated text-text-secondary'
                              }`}
                            >
                              {p.phase}
                            </span>
                          </td>
                          <td className="px-3 py-2.5">
                            <span className={`rounded-md px-2 py-0.5 text-xs ${riskCls}`}>
                              {p.risk}
                            </span>
                          </td>
                          <td className="tabular-nums px-3 py-2.5 text-right text-text-primary">
                            {formatBytes(p.size_bytes)}
                          </td>
                          <td className="px-4 py-2.5">
                            <div className="flex items-center gap-2.5">
                              <div className="h-1.5 w-20 shrink-0 overflow-hidden rounded-full bg-surface-elevated">
                                <div
                                  className={`h-full rounded-full ${
                                    p.phase === 'fastbootd' ? 'bg-info' : 'bg-brand'
                                  }`}
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                              <span className="truncate font-sans text-xs text-text-muted">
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
            </section>
          )}
        </div>
      )}
    </div>
  );
}
