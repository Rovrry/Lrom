import { useState } from 'react';
import { WarningOctagon, X } from '@phosphor-icons/react';

interface ConfirmModalProps {
  open: boolean;
  title: string;
  description: string;
  bullets: string[];
  confirmWord: string;
  confirmLabel: string;
  onCancel: () => void;
  onConfirm: () => void;
}

export function ConfirmModal({
  open,
  title,
  description,
  bullets,
  confirmWord,
  confirmLabel,
  onCancel,
  onConfirm,
}: ConfirmModalProps) {
  const [typed, setTyped] = useState('');

  if (!open) return null;

  const matched = typed.trim() === confirmWord;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-modal-title"
    >
      <div className="w-full max-w-lg rounded-2xl border border-danger/50 bg-surface shadow-2xl">
        <div className="flex items-start justify-between border-b border-border-subtle px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-danger/15 text-danger">
              <WarningOctagon size={22} weight="duotone" aria-hidden="true" />
            </div>
            <div>
              <h2 id="confirm-modal-title" className="text-base font-semibold text-text-primary">
                {title}
              </h2>
              <p className="text-xs text-text-secondary">{description}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              setTyped('');
              onCancel();
            }}
            className="rounded-lg p-1.5 text-text-muted transition-colors hover:bg-surface-hover hover:text-text-primary"
            aria-label="关闭弹窗"
          >
            <X size={18} />
          </button>
        </div>

        <div className="space-y-4 px-6 py-5">
          <ul className="space-y-2 rounded-xl border border-danger/25 bg-danger/5 p-3.5 text-sm text-text-primary">
            {bullets.map((b, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-danger" />
                <span>{b}</span>
              </li>
            ))}
          </ul>

          <div>
            <label className="mb-1.5 block text-xs text-text-secondary">
              请输入 <code className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-danger">{confirmWord}</code> 以确认执行：
            </label>
            <input
              type="text"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder={confirmWord}
              autoFocus
              className="w-full rounded-xl border border-border-strong bg-canvas px-3.5 py-2.5 font-mono text-sm text-text-primary placeholder:text-text-muted focus:border-danger focus:outline-none"
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-border-subtle px-6 py-4">
          <button
            type="button"
            onClick={() => {
              setTyped('');
              onCancel();
            }}
            className="rounded-xl border border-border-strong bg-surface-elevated px-4 py-2 text-sm font-medium text-text-primary transition-colors hover:bg-surface-hover"
          >
            取消
          </button>
          <button
            type="button"
            disabled={!matched}
            onClick={() => {
              setTyped('');
              onConfirm();
            }}
            className="rounded-xl bg-danger px-4 py-2 text-sm font-semibold text-white transition-all hover:bg-red-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
