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
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">一加离线 Root 管理</h1>
        <p className="mt-1 text-sm text-text-secondary">
          通过修补同版本全量包中的 <code className="font-mono text-info">init_boot.img</code> 获取 Root，全流程自动留存原厂镜像支持一键回滚。
        </p>
      </div>

      {/* 管理器下载（唯一联网功能） */}
      <div className="rounded-2xl border border-border-subtle bg-surface p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
            <CloudArrowDown size={18} weight="duotone" className="text-info" aria-hidden="true" />
            <span>下载 Root 管理器 APK（工具箱唯一联网功能）</span>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-ok/10 px-2.5 py-0.5 text-[11px] text-ok">
            <ShieldCheck size={13} aria-hidden="true" />
            仅允许 GitHub HTTPS + SHA-256 核验
          </span>
        </div>

        <div className="grid gap-3 md:grid-cols-2">
          {sources.map((s) => {
            const active = selectedSource === s.key;
            return (
              <button
                key={s.key}
                type="button"
                onClick={() => setSelectedSource(s.key)}
                className={`rounded-xl border p-3.5 text-left transition-colors ${
                  active
                    ? 'border-brand bg-brand/10'
                    : 'border-border-subtle bg-surface-elevated hover:border-border-strong'
                }`}
              >
                <div className="text-sm font-semibold text-text-primary">{s.label}</div>
                <div className="mt-0.5 font-mono text-xs text-text-muted">github.com/{s.repo}</div>
              </button>
            );
          })}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-4">
          <div className="inline-flex rounded-xl border border-border-subtle bg-canvas p-1 text-xs">
            <button
              type="button"
              onClick={() => setChannel('stable')}
              className={`rounded-lg px-3 py-1.5 font-medium transition-colors ${
                channel === 'stable' ? 'bg-surface-elevated text-text-primary' : 'text-text-muted'
              }`}
            >
              正式版 (Stable)
            </button>
            <button
              type="button"
              onClick={() => setChannel('beta')}
              className={`rounded-lg px-3 py-1.5 font-medium transition-colors ${
                channel === 'beta' ? 'bg-surface-elevated text-text-primary' : 'text-text-muted'
              }`}
            >
              测试版 (Beta)
            </button>
          </div>

          <button
            type="button"
            onClick={handleDownload}
            disabled={busy || !paths?.configured}
            className="inline-flex items-center gap-1.5 rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:opacity-45"
          >
            <CloudArrowDown size={15} weight="bold" aria-hidden="true" />
            {paths?.configured ? '下载 APK 到数据目录' : '请先选择数据目录'}
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className={paths?.configured ? 'font-mono text-text-muted' : 'font-medium text-warn'}>
            {paths?.configured
              ? `Root 文件保存目录：${paths.root_work_dir}`
              : '未设置自定义数据目录：请先选择目录后再下载管理器 APK'}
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
                onClick={() => onOpenFolder(paths.root_work_dir)}
                className="inline-flex items-center gap-1 rounded-lg border border-border-subtle bg-canvas px-2.5 py-1 text-[11px] font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
              >
                <ArrowSquareOut size={13} aria-hidden="true" />
                打开目录
              </button>
            )}
          </div>
        </div>
      </div>

      {/* 离线修补与回滚说明卡 */}
      <div className="rounded-2xl border border-border-subtle bg-surface p-5">
        <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-text-primary">
          <Cpu size={18} weight="duotone" className="text-brand" aria-hidden="true" />
          <span>离线修补 init_boot 与原厂回滚流程</span>
        </div>
        <p className="text-xs leading-relaxed text-text-secondary">
          一加 Android 13+ 机型（GKI 2.0）默认通过 <code className="font-mono text-text-primary">init_boot</code> 携带 ramdisk。为确保每步交互核对 KMI 与刷入通道（Fastboot / FastbootD），可直接在终端执行：
        </p>
        <div className="mt-3 space-y-2 rounded-xl bg-canvas p-4 font-mono text-xs text-text-secondary">
          <div className="flex items-center gap-2 text-info">
            <Terminal size={14} aria-hidden="true" />
            <span># 1. 预演检查 init_boot ramdisk 与 KMI 版本</span>
          </div>
          <div className="text-text-primary">lrom root --dry-run</div>
          <div className="mt-2 flex items-center gap-2 text-info">
            <Terminal size={14} aria-hidden="true" />
            <span># 2. 执行离线 ksud 修补并刷入（自动备份原厂至 root-work/）</span>
          </div>
          <div className="text-text-primary">lrom root --flash-mode fastboot</div>
          <div className="mt-2 flex items-center gap-2 text-warn">
            <Terminal size={14} aria-hidden="true" />
            <span># 失败回滚：刷回 root-work/ 中留存的原厂 init_boot</span>
          </div>
          <div className="text-text-primary">fastboot flash init_boot root-work/init_boot-stock-*.img</div>
        </div>
      </div>
    </div>
  );
}
