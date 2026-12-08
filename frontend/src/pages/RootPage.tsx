import { useState } from 'react';
import {
  ArrowSquareOut,
  CloudArrowDown,
  Cpu,
  FolderOpen,
  ShieldCheck,
  Terminal,
} from '@phosphor-icons/react';
import { api, type DataPaths, type ManagerSourceItem } from '@/api/client';

interface RootPageProps {
  sources: ManagerSourceItem[];
  paths: DataPaths | null;
  busy: boolean;
  onPickDataDir: () => void;
  onOpenFolder: (path?: string) => void;
  onNotify: (msg: string, level?: 'info' | 'ok' | 'warn' | 'error') => void;
}

export function RootPage({
  sources,
  paths,
  busy,
  onPickDataDir,
  onOpenFolder,
  onNotify,
}: RootPageProps) {
  const [selectedSource, setSelectedSource] = useState(sources[0]?.key ?? 'ksu');
  const [channel, setChannel] = useState<'stable' | 'beta'>('stable');

  const handleDownload = async () => {
    try {
      await api.fetchManager(selectedSource, channel);
      onNotify('已启动 Root 管理器 APK 下载（HTTPS + SHA-256 校验）。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '下载失败', 'error');
    }
  };

  return (
    <div className="grid items-start gap-5 xl:grid-cols-12">
      {/* 左 7 列：管理器 APK 下载（唯一联网功能） */}
      <section className="surface-card rounded-2xl border border-border-subtle p-5 xl:col-span-7">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="flex items-center gap-2 text-base font-semibold text-text-primary">
              <CloudArrowDown size={18} weight="duotone" className="text-info" aria-hidden="true" />
              <span>下载 Root 管理器 APK</span>
            </h1>
            <p className="mt-0.5 text-xs text-text-secondary">
              工具箱唯一联网功能，仅访问官方 GitHub Releases 并强制核验 SHA-256。
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-ok/12 px-2.5 py-0.5 text-xs font-medium text-ok">
            <ShieldCheck size={14} aria-hidden="true" />
            HTTPS + SHA-256
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Root 管理器来源">
          {sources.map((s) => {
            const active = selectedSource === s.key;
            return (
              <button
                key={s.key}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setSelectedSource(s.key)}
                className={`rounded-xl border p-3.5 text-left transition-colors ${
                  active
                    ? 'border-brand/70 bg-brand/8'
                    : 'border-border-subtle bg-canvas/60 hover:border-border-strong hover:bg-surface-elevated'
                }`}
              >
                <div className="flex items-center gap-2">
                  <span
                    className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${
                      active ? 'border-brand bg-brand' : 'border-border-strong'
                    }`}
                  >
                    {active && <span className="h-1.5 w-1.5 rounded-full bg-white" />}
                  </span>
                  <span className="text-sm font-semibold text-text-primary">{s.label}</span>
                </div>
                <div className="mt-1 pl-6 font-mono text-xs text-text-muted">github.com/{s.repo}</div>
              </button>
            );
          })}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-4">
          <div
            className="inline-flex rounded-xl border border-border-subtle bg-canvas p-1 text-xs"
            role="radiogroup"
            aria-label="发布渠道"
          >
            <button
              type="button"
              role="radio"
              aria-checked={channel === 'stable'}
              onClick={() => setChannel('stable')}
              className={`h-8 rounded-lg px-3 font-medium transition-colors ${
                channel === 'stable' ? 'bg-surface-elevated text-text-primary' : 'text-text-muted hover:text-text-primary'
              }`}
            >
              正式版 (Stable)
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={channel === 'beta'}
              onClick={() => setChannel('beta')}
              className={`h-8 rounded-lg px-3 font-medium transition-colors ${
                channel === 'beta' ? 'bg-surface-elevated text-text-primary' : 'text-text-muted hover:text-text-primary'
              }`}
            >
              测试版 (Beta)
            </button>
          </div>

          <button
            type="button"
            onClick={handleDownload}
            disabled={busy || !paths?.configured}
            className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-brand px-4 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-45"
          >
            <CloudArrowDown size={15} weight="bold" aria-hidden="true" />
            {paths?.configured ? '下载 APK 到数据目录' : '请先选择数据目录'}
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border-subtle bg-canvas px-3.5 py-2.5 text-xs">
          <span className={paths?.configured ? 'truncate font-mono text-text-muted' : 'font-medium text-warn'}>
            {paths?.configured
              ? `保存目录：${paths.root_work_dir}`
              : '未设置自定义数据目录：请先选择目录后再下载管理器 APK'}
          </span>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={onPickDataDir}
              className="inline-flex h-7 items-center gap-1 rounded-lg border border-border-strong bg-surface-elevated px-2.5 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
            >
              <FolderOpen size={13} aria-hidden="true" />
              {paths?.configured ? '更改目录' : '选择目录'}
            </button>
            {paths?.configured && (
              <button
                type="button"
                onClick={() => onOpenFolder(paths.root_work_dir)}
                className="inline-flex h-7 items-center gap-1 rounded-lg border border-border-subtle bg-surface px-2.5 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              >
                <ArrowSquareOut size={13} aria-hidden="true" />
                打开目录
              </button>
            )}
          </div>
        </div>
      </section>

      {/* 右 5 列：离线修补 init_boot 与原厂回滚流程 */}
      <section className="surface-card rounded-2xl border border-border-subtle p-5 xl:sticky xl:top-0 xl:col-span-5">
        <div className="mb-2.5 flex items-center gap-2 text-base font-semibold text-text-primary">
          <Cpu size={18} weight="duotone" className="text-info" aria-hidden="true" />
          <span>离线修补与原厂回滚</span>
        </div>
        <p className="text-xs leading-relaxed text-text-secondary">
          一加 Android 13+（GKI 2.0）默认通过 <code className="font-mono text-text-primary">init_boot.img</code> 携带 ramdisk。为确保每步交互核对 KMI 与通道，可在终端执行：
        </p>

        <div className="mt-4 space-y-3 rounded-xl border border-border-subtle bg-canvas p-4 font-mono text-xs">
          <div>
            <div className="flex items-center gap-1.5 text-info">
              <Terminal size={14} aria-hidden="true" />
              <span># 1. 预演检查 init_boot ramdisk 与 KMI</span>
            </div>
            <div className="mt-1 text-text-primary">lrom root --dry-run</div>
          </div>

          <div className="border-t border-border-subtle pt-3">
            <div className="flex items-center gap-1.5 text-info">
              <Terminal size={14} aria-hidden="true" />
              <span># 2. 离线修补并刷入（自动留存原厂底图）</span>
            </div>
            <div className="mt-1 text-text-primary">lrom root --flash-mode fastboot</div>
          </div>

          <div className="border-t border-border-subtle pt-3">
            <div className="flex items-center gap-1.5 text-warn">
              <Terminal size={14} aria-hidden="true" />
              <span># 3. 异常回滚：刷回原厂 init_boot</span>
            </div>
            <div className="mt-1 break-all text-text-primary">
              fastboot flash init_boot {paths?.configured ? paths.root_work_dir : 'root-work'}/init_boot-stock-*.img
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
