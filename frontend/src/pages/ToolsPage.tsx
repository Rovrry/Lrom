import { useEffect, useState } from 'react';
import {
  ArrowsClockwise,
  CheckCircle,
  FirstAidKit,
  Info,
  Power,
  ShieldCheck,
  Stethoscope,
  Trash,
  Warning,
  XCircle,
} from '@phosphor-icons/react';
import {
  api,
  formatBytes,
  type DataPaths,
  type DeviceState,
  type FbdDiagnoseResponse,
  type SelfcheckResponse,
  type UninstallInfoResponse,
} from '@/api/client';
import { ConfirmModal } from '@/components/ConfirmModal';
import { DataDirCard } from '@/components/DataDirCard';

interface ToolsPageProps {
  device: DeviceState;
  paths: DataPaths | null;
  savingDataDir: boolean;
  busy: boolean;
  onPickDataDir: () => void;
  onSaveDataDir: (path: string) => void;
  onOpenFolder: (path?: string) => void;
  onNotify: (msg: string, level?: 'info' | 'ok' | 'warn' | 'error') => void;
}

export function ToolsPage({
  device,
  paths,
  savingDataDir,
  busy,
  onPickDataDir,
  onSaveDataDir,
  onOpenFolder,
  onNotify,
}: ToolsPageProps) {
  const [selfcheck, setSelfcheck] = useState<SelfcheckResponse | null>(null);
  const [checking, setChecking] = useState(false);
  const [diag, setDiag] = useState<FbdDiagnoseResponse | null>(null);
  const [diagnosing, setDiagnosing] = useState(false);
  const [uninstallInfo, setUninstallInfo] = useState<UninstallInfoResponse | null>(null);
  const [removeDeb, setRemoveDeb] = useState(true);
  const [removePathLink, setRemovePathLink] = useState(true);
  const [removeConfig, setRemoveConfig] = useState(true);
  const [removeWork, setRemoveWork] = useState(false);
  const [removeRootWork, setRemoveRootWork] = useState(false);
  const [uninstallModal, setUninstallModal] = useState(false);

  const loadUninstallInfo = async () => {
    try {
      const info = await api.getUninstallInfo();
      setUninstallInfo(info);
      setRemoveDeb(info.deb_installed);
    } catch {
      // ignore initial probe errors
    }
  };

  const runCheck = async () => {
    setChecking(true);
    try {
      const res = await api.getSelfcheck();
      setSelfcheck(res);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '自检失败', 'error');
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    void runCheck();
    void loadUninstallInfo();
  }, [paths?.data_dir]);

  const handleReboot = async (target: 'system' | 'bootloader' | 'fastboot' | 'recovery') => {
    try {
      await api.rebootDevice(target);
      onNotify(`已发送重启指令：${target}`, 'ok');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '重启失败', 'error');
    }
  };

  const handleDiagnose = async () => {
    setDiagnosing(true);
    try {
      const res = await api.diagnoseFbd();
      setDiag(res);
      onNotify('FastbootD 救砖路径诊断完成（只读）。', 'ok');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '诊断失败', 'error');
    } finally {
      setDiagnosing(false);
    }
  };

  const handleRepairFbd = async () => {
    try {
      await api.repairFbd();
      onNotify('已启动修复 FastbootD 任务，请关注底部实时日志。', 'info');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '启动修复失败', 'error');
    }
  };

  const handleConfirmUninstall = async () => {
    setUninstallModal(false);
    try {
      await api.executeUninstall({
        confirmed: true,
        remove_deb: Boolean(uninstallInfo?.deb_installed && removeDeb),
        remove_path_link: removePathLink,
        remove_config: removeConfig,
        remove_work: removeWork,
        remove_root_work: removeRootWork,
      });
      onNotify('安全卸载任务已启动，可在底部日志查看清理进度。', 'info');
      window.setTimeout(() => void loadUninstallInfo(), 1500);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '卸载失败', 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">Linux 环境自检与一加救砖工具</h1>
        <p className="mt-1 text-sm text-text-secondary">
          一站式检查 adb / fastboot / udev 权限、切换设备重启模式、执行 FastbootD 诊断修复或安全卸载工具箱。
        </p>
      </div>

      {/* 统一自定义数据目录设置 */}
      {paths && (
        <DataDirCard
          paths={paths}
          variant="card"
          saving={savingDataDir}
          onPickFolder={onPickDataDir}
          onSavePath={onSaveDataDir}
          onOpenFolder={onOpenFolder}
        />
      )}

      {/* 环境自检 */}
      <div className="rounded-2xl border border-border-subtle bg-surface p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-text-primary">系统环境自检</h2>
            {selfcheck && (
              <p className="mt-0.5 text-xs text-text-secondary">
                {selfcheck.ok
                  ? `通过（${selfcheck.warns} 项提示，无阻塞错误）`
                  : `发现 ${selfcheck.errors} 项错误、${selfcheck.warns} 项警告`}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={runCheck}
            disabled={checking}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-3.5 py-2 text-xs font-medium text-text-primary hover:bg-surface-hover disabled:opacity-50"
          >
            <ArrowsClockwise size={14} className={checking ? 'animate-spin' : ''} aria-hidden="true" />
            重新检测
          </button>
        </div>

        {selfcheck && (
          <div className="divide-y divide-border-subtle/70">
            {selfcheck.items.map((it, idx) => {
              const Icon =
                it.level === 'ok'
                  ? CheckCircle
                  : it.level === 'error'
                    ? XCircle
                    : it.level === 'warn'
                      ? Warning
                      : Info;
              const cls =
                it.level === 'ok'
                  ? 'text-ok'
                  : it.level === 'error'
                    ? 'text-danger'
                    : it.level === 'warn'
                      ? 'text-warn'
                      : 'text-info';
              return (
                <div key={idx} className="flex items-start gap-3 py-3.5 text-sm">
                  <Icon size={19} weight="duotone" className={`mt-0.5 shrink-0 ${cls}`} />
                  <div className="min-w-0 flex-1">
                    <div className="font-medium text-text-primary">{it.title}</div>
                    {it.detail && (
                      <div className="mt-1 font-mono text-xs whitespace-pre-wrap text-text-secondary">
                        {it.detail}
                      </div>
                    )}
                    {it.fix && (
                      <pre className="mt-2 overflow-x-auto rounded-lg border border-border-subtle bg-canvas px-3.5 py-2.5 font-mono text-xs text-info">
                        {it.fix}
                      </pre>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 设备重启控制 + FastbootD 诊断修复 */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-border-subtle bg-surface p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-text-primary">
            <Power size={18} weight="duotone" className="text-info" aria-hidden="true" />
            <span>设备模式切换与重启</span>
          </div>
          <p className="mb-4 text-xs text-text-secondary">
            当前设备状态：{device.present ? `${device.model || device.codename} (${device.mode})` : '未连接'}
          </p>
          <div className="grid grid-cols-2 gap-2.5">
            {(
              [
                ['system', '重启到系统'],
                ['bootloader', '进入 Fastboot (BL)'],
                ['fastboot', '进入 FastbootD'],
                ['recovery', '进入 Recovery'],
              ] as const
            ).map(([target, label]) => (
              <button
                key={target}
                type="button"
                disabled={!device.present}
                onClick={() => handleReboot(target)}
                className="rounded-xl border border-border-strong bg-surface-elevated px-3 py-2.5 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover disabled:cursor-not-allowed disabled:opacity-40"
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-border-subtle bg-surface p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-text-primary">
            <FirstAidKit size={18} weight="duotone" className="text-brand" aria-hidden="true" />
            <span>FastbootD 诊断与修复</span>
          </div>
          <p className="mb-4 text-xs leading-relaxed text-text-secondary">
            只读探针判断设备应走常规线刷、修复 FastbootD（刷回 recovery）还是仅 FastbootD 救砖通道。
          </p>
          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={handleDiagnose}
              disabled={diagnosing}
              className="inline-flex items-center gap-1.5 rounded-xl border border-border-strong bg-surface-elevated px-3.5 py-2 text-xs font-medium text-text-primary hover:bg-surface-hover disabled:opacity-50"
            >
              <Stethoscope size={15} aria-hidden="true" />
              {diagnosing ? '诊断中...' : '只读救砖诊断'}
            </button>
            <button
              type="button"
              onClick={handleRepairFbd}
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-xl bg-warn px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-45"
            >
              <FirstAidKit size={15} weight="bold" aria-hidden="true" />
              修复 FastbootD
            </button>
          </div>

          {diag && (
            <pre className="mt-3 overflow-x-auto rounded-xl border border-border-subtle bg-canvas p-3 font-mono text-xs leading-relaxed text-text-secondary">
              {diag.lines.join('\n')}
            </pre>
          )}
        </div>
      </div>

      {/* 安全一键卸载 Lrom 工具箱 */}
      {uninstallInfo && (
        <div className="rounded-2xl border border-border-subtle bg-surface p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
              <Trash size={18} weight="duotone" className="text-danger" aria-hidden="true" />
              <span>一键卸载 Lrom 工具箱</span>
            </div>
            <span className="rounded-full border border-border-strong bg-surface-elevated px-3 py-0.5 text-xs font-medium text-text-secondary">
              当前形态：{uninstallInfo.mode_label}
            </span>
          </div>

          <p className="mb-4 text-xs leading-relaxed text-text-secondary">
            仅移除 Lrom 自身组件与勾选的临时目录，绝不卸载系统全局的 <code className="font-mono">adb / fastboot / python3</code>。
          </p>

          <div className="space-y-2.5 text-xs">
            {uninstallInfo.deb_installed && (
              <label className="flex items-center justify-between rounded-xl border border-border-subtle bg-canvas px-3.5 py-2.5">
                <span className="flex items-center gap-2.5 font-medium text-text-primary">
                  <input
                    type="checkbox"
                    checked={removeDeb}
                    onChange={(e) => setRemoveDeb(e.target.checked)}
                    className="accent-brand"
                  />
                  卸载 Debian 软件包本体（通过系统授权弹窗执行 pkexec apt-get purge lrom）
                </span>
                <span className="font-mono text-text-muted">.deb</span>
              </label>
            )}

            {uninstallInfo.items.map((it) => {
              if (it.key === 'venv') return null;
              const checked =
                it.key === 'config'
                  ? removeConfig
                  : it.key === 'path_link'
                    ? removePathLink
                    : it.key === 'work'
                      ? removeWork
                      : removeRootWork;
              const setter =
                it.key === 'config'
                  ? setRemoveConfig
                  : it.key === 'path_link'
                    ? setRemovePathLink
                    : it.key === 'work'
                      ? setRemoveWork
                      : setRemoveRootWork;
              return (
                <label
                  key={it.key}
                  className="flex items-center justify-between gap-3 rounded-xl border border-border-subtle bg-canvas px-3.5 py-2.5"
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => setter(e.target.checked)}
                      className="accent-brand"
                    />
                    <span className="min-w-0">
                      <span className="block font-medium text-text-primary">{it.label}</span>
                      <span className="block truncate font-mono text-[0.75rem] text-text-muted">
                        {it.path}
                      </span>
                    </span>
                  </span>
                  <span className="shrink-0 font-mono text-text-secondary">
                    {it.exists ? formatBytes(it.size_bytes) : '不存在'}
                  </span>
                </label>
              );
            })}
          </div>

          {uninstallInfo.protected_backups && (
            <div className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-ok/40 bg-ok/10 px-3.5 py-2.5 text-xs text-ok-ink">
              <span className="flex items-center gap-2 font-medium">
                <ShieldCheck size={16} weight="duotone" className="shrink-0 text-ok" aria-hidden="true" />
                <span>{uninstallInfo.protected_backups.label}</span>
              </span>
              <span className="shrink-0 font-mono">
                {uninstallInfo.protected_backups.exists
                  ? formatBytes(uninstallInfo.protected_backups.size_bytes)
                  : '未创建'}
              </span>
            </div>
          )}

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-text-muted">
              {uninstallInfo.mode === 'portable'
                ? `免安装版清理配置后，直接删除目录 ${uninstallInfo.repo_dir} 即可完全移除。`
                : '执行前需输入 UNINSTALL 进行二次确认。'}
            </span>
            <button
              type="button"
              disabled={busy}
              onClick={() => setUninstallModal(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-danger px-4 py-2 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-45"
            >
              <Trash size={14} weight="bold" aria-hidden="true" />
              卸载所选项目
            </button>
          </div>
        </div>
      )}

      <ConfirmModal
        open={uninstallModal}
        title="确认卸载 Lrom 工具箱"
        description="只清理下方已勾选项目，backups/ 设备分区备份目录受永久保护"
        bullets={[
          ...(uninstallInfo?.deb_installed && removeDeb
            ? ['将调用系统授权弹窗卸载 Debian 软件包 lrom（apt-get purge）']
            : []),
          ...(removeConfig ? ['将清理用户配置文件目录（~/.config/lrom）'] : []),
          ...(removePathLink ? ['将清理用户 PATH 软链（~/.local/bin/lrom）与本地 .venv'] : []),
          ...(removeWork ? ['将删除临时解包镜像目录（work/）'] : []),
          ...(removeRootWork ? ['将删除 Root 临时目录（root-work/）'] : []),
          'backups/ 目录受保护，不会被删除；系统 adb / fastboot 不会被卸载',
        ]}
        confirmWord="UNINSTALL"
        confirmLabel="确认执行卸载"
        onCancel={() => setUninstallModal(false)}
        onConfirm={handleConfirmUninstall}
      />
    </div>
  );
}
