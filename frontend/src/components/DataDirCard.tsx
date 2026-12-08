import { useEffect, useState } from 'react';
import {
  ArrowSquareOut,
  CheckCircle,
  FolderOpen,
  FolderSimplePlus,
  WarningCircle,
} from '@phosphor-icons/react';
import type { DataPaths } from '@/api/client';

interface DataDirCardProps {
  paths: DataPaths;
  variant: 'banner' | 'card';
  saving: boolean;
  onPickFolder: () => void;
  onSavePath: (path: string) => void;
  onOpenFolder: (path?: string) => void;
}

export function DataDirCard({
  paths,
  variant,
  saving,
  onPickFolder,
  onSavePath,
  onOpenFolder,
}: DataDirCardProps) {
  const [input, setInput] = useState(paths.data_dir || paths.suggested_data_dir);

  useEffect(() => {
    setInput(paths.data_dir || paths.suggested_data_dir);
  }, [paths.data_dir, paths.suggested_data_dir]);

  if (variant === 'banner') {
    return (
      <div className="mb-6 rounded-2xl border border-warn/55 bg-warn/10 p-5">
        <div className="flex items-start gap-3">
          <WarningCircle
            size={22}
            weight="duotone"
            className="mt-0.5 shrink-0 text-warn"
            aria-hidden="true"
          />
          <div className="min-w-0 flex-1">
            <h2 className="text-sm font-semibold text-text-primary">
              请先选择自定义数据目录（统一存放解包、Root 与备份）
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-text-secondary">
              桌面版不会静默写入隐藏路径：所选目录下将统一管理{' '}
              <code className="font-mono text-text-primary">work/</code>、
              <code className="font-mono text-text-primary">root-work/</code> 与{' '}
              <code className="font-mono text-text-primary">backups/</code>。
            </p>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2.5">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={paths.suggested_data_dir}
            className="h-9 min-w-[260px] flex-1 rounded-xl border border-border-strong bg-canvas px-3.5 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
          />
          <button
            type="button"
            onClick={onPickFolder}
            disabled={saving}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-brand px-4 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:opacity-50"
          >
            <FolderSimplePlus size={15} weight="bold" aria-hidden="true" />
            选择文件夹
          </button>
          <button
            type="button"
            onClick={() => onSavePath(input)}
            disabled={saving || !input.trim()}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-45"
          >
            <CheckCircle size={15} aria-hidden="true" />
            {saving ? '保存中...' : '确认使用此路径'}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="surface-card rounded-2xl border border-border-subtle p-5">
      <div className="mb-3.5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
            <FolderOpen size={18} weight="duotone" className="text-info" aria-hidden="true" />
            <span>统一自定义数据目录</span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                paths.configured ? 'bg-ok/15 text-ok' : 'bg-warn/15 text-warn'
              }`}
            >
              {paths.configured ? '已配置' : '未设置'}
            </span>
          </div>
          <p className="mt-1 text-xs text-text-secondary">
            .deb 桌面版与系统安装的 <code className="font-mono">lrom</code> 共用此目录；免安装终端 CLI 版仍保持当前目录相对路径不变。
          </p>
        </div>
        {paths.configured && (
          <button
            type="button"
            onClick={() => onOpenFolder(paths.data_dir)}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border-strong bg-surface-elevated px-3 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover"
          >
            <ArrowSquareOut size={14} aria-hidden="true" />
            打开根目录
          </button>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={paths.suggested_data_dir}
          className="h-9 min-w-[240px] flex-1 rounded-xl border border-border-strong bg-canvas px-3.5 font-mono text-xs text-text-primary placeholder:text-text-muted focus:border-info focus:outline-none"
        />
        <button
          type="button"
          onClick={onPickFolder}
          disabled={saving}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-brand px-4 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:opacity-50"
        >
          <FolderSimplePlus size={15} weight="bold" aria-hidden="true" />
          选择文件夹
        </button>
        <button
          type="button"
          onClick={() => onSavePath(input)}
          disabled={saving || !input.trim()}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-4 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover disabled:opacity-45"
        >
          <CheckCircle size={15} aria-hidden="true" />
          {saving ? '保存中...' : '保存目录'}
        </button>
      </div>

      {paths.configured && (
        <div className="mt-4 grid gap-2.5 md:grid-cols-3">
          {(
            [
              ['ROM 解包 (work)', paths.work_dir],
              ['Root 文件 (root-work)', paths.root_work_dir],
              ['分区备份 (backups)', paths.backups_dir],
            ] as const
          ).map(([label, dir]) => (
            <div
              key={label}
              className="flex items-center justify-between gap-2 rounded-xl border border-border-subtle bg-canvas px-3 py-2 text-xs"
            >
              <div className="min-w-0">
                <div className="font-medium text-text-secondary">{label}</div>
                <div className="mt-0.5 truncate font-mono text-text-muted" title={dir}>
                  {dir}
                </div>
              </div>
              <button
                type="button"
                onClick={() => onOpenFolder(dir)}
                className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-border-subtle bg-surface-elevated text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
                title={`打开 ${dir}`}
                aria-label={`打开 ${label}`}
              >
                <ArrowSquareOut size={14} aria-hidden="true" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
