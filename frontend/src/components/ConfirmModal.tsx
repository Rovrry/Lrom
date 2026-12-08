import { useEffect, useState } from 'react';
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

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setTyped('');
        onCancel();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onCancel]);

  if (!open) return null;

  const matched = typed.trim() === confirmWord;

  const closeModal = () => {
    setTyped('');
    onCancel();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeModal();
      }}
    >
      <div className="glass-popover w-full max-w-lg rounded-2xl border border-danger/55">
        <div className="flex items-start justify-between gap-3 border-b border-border-subtle px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-danger/15 text-danger">
              <WarningOctagon size={22} weight="duotone" aria-hidden="true" />
            </div>
            <div>
              <h2 id="confirm-modal-title" className="text-base font-semibold text-text-primary">
                {title}
              </h2>
              <p className="mt-0.5 text-xs text-text-secondary">{description}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={closeModal}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-text-muted transition-colors hover:bg-surface-hover hover:text-text-primary"
            aria-label="关闭弹窗"
          >
            <X size={16} />
          </button>
        </div>

        <div className="space-y-4 px-6 py-5">
          <ul className="space-y-2 rounded-xl border border-danger/25 bg-danger/5 p-3.5 text-sm text-text-primary">
            {bullets.map((b, idx) => (
              <li key={idx} className="flex items-start gap-2.5">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-danger" />
                <span className="leading-relaxed">{b}</span>
              </li>
            ))}
          </ul>

          <div>
            <label className="mb-1.5 block text-xs text-text-secondary">
              请输入{' '}
              <code className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono font-semibold text-danger">
                {confirmWord}
              </code>{' '}
              以确认执行（按 Esc 可随时取消）：
            </label>
            <input
              type="text"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder={confirmWord}
              autoFocus
              className="h-10 w-full rounded-xl border border-border-strong bg-canvas px-3.5 font-mono text-sm text-text-primary placeholder:text-text-muted focus:border-danger focus:outline-none"
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-border-subtle px-6 py-4">
          <button
            type="button"
            onClick={closeModal}
            className="h-9 rounded-xl border border-border-strong bg-surface-elevated px-4 text-sm font-medium text-text-primary transition-colors hover:bg-surface-hover"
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
            className="h-9 rounded-xl bg-danger px-4 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
