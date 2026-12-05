export interface DeviceState {
  present: boolean;
  mode: string;
  serial: string;
  model: string;
  codename: string;
  slot: string;
  build_id: string;
  android_version: string;
  locked: string;
}

export interface PackageSummary {
  path: string;
  name: string;
  size_bytes: number;
  unpacked: boolean;
  image_dir: string;
  unpacked_count: number;
  kind?: string;
  verdict?: string;
  flashable?: boolean;
  product_name?: string;
  pre_device?: string;
  version_name?: string;
  display_os_version?: string;
  android_version?: string;
  security_patch?: string;
  ota_type?: string;
  partition_count?: number;
}

export interface LogEntry {
  ts: number;
  level: 'info' | 'ok' | 'warn' | 'error';
  text: string;
}

export interface TaskInfo {
  id: string;
  kind: string;
  title: string;
  status: 'running' | 'ok' | 'error' | 'cancelled';
  progress: number;
  stage: string;
  elapsed: number;
  error: string;
  result?: Record<string, unknown> | null;
  log_count: number;
  logs?: LogEntry[];
}

export interface ManagerSourceItem {
  key: string;
  label: string;
  repo: string;
}

export interface DataPaths {
  configured: boolean;
  data_dir: string;
  work_dir: string;
  root_work_dir: string;
  backups_dir: string;
  suggested_data_dir: string;
  config_path: string;
  is_deb: boolean;
}

export interface AppStateResponse {
  version: string;
  device: DeviceState;
  package: PackageSummary | null;
  active_task: TaskInfo | null;
  recent_tasks: TaskInfo[];
  manager_sources: ManagerSourceItem[];
  paths?: DataPaths;
}

export interface SelfcheckItem {
  key: string;
  level: 'ok' | 'warn' | 'error' | 'info';
  title: string;
  detail: string;
  fix: string;
}

export interface SelfcheckResponse {
  ok: boolean;
  errors: number;
  warns: number;
  items: SelfcheckItem[];
}

export interface PartitionInfo {
  name: string;
  size_bytes: number;
  ops: number;
  op_types: string[];
  needs_source: boolean;
  phase: string;
  risk: string;
  reason: string;
}

export interface InspectResponse {
  package: PackageSummary | null;
  verdict: string;
  flashable: boolean;
  package_flashable: boolean;
  device_blocked: boolean;
  findings: { severity: string; message: string }[];
  device_match: { severity: string; message: string }[];
  partitions: PartitionInfo[];
}

export interface ArbCheckResponse {
  model_code: string;
  codename: string;
  package_version: string;
  device_version: string;
  arb: {
    risk: string;
    blocks: boolean;
    message: string;
    details: string[];
  };
  edl: {
    risk: string;
    dangerous: boolean;
    message: string;
    details: string[];
  };
  xbl_config: {
    arb: number;
    major: number;
    minor: number;
    path: string;
  } | null;
}

export interface DryRunResponse {
  mode: string;
  mode_label: string;
  recreate_logical: boolean;
  to_opposite_slot: boolean;
  fbd_only: boolean;
  plan: {
    summary: {
      total_ops: number;
      active_ops: number;
      blocked_ops: number;
      total_bytes: number;
      fastboot_ops: number;
      fastbootd_ops: number;
    };
    notes: string[];
  };
  issues: { severity: string; message: string }[];
  report: string;
  arb: ArbCheckResponse['arb'];
  edl: ArbCheckResponse['edl'];
  device_blocked: boolean;
  device_match: { severity: string; message: string }[];
}

export interface FbdDiagnoseResponse {
  state: string;
  recommendation: string;
  lines: string[];
  notes: string[];
}

export interface UninstallPathItem {
  key: string;
  label: string;
  path: string;
  exists: boolean;
  size_bytes: number;
  protected: boolean;
}

export interface UninstallInfoResponse {
  mode: 'deb' | 'path_venv' | 'portable';
  mode_label: string;
  deb_installed: boolean;
  items: UninstallPathItem[];
  protected_backups: UninstallPathItem | null;
  repo_dir: string;
}

function getToken(): string {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="lrom-token"]');
  return meta?.content ?? '';
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      'X-Lrom-Token': getToken(),
      ...(init?.headers ?? {}),
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error((data as { error?: string }).error || `请求失败 (${res.status})`);
  }
  return data as T;
}

export const api = {
  getState: () => request<AppStateResponse>('/api/state'),
  refreshDevice: () => request<{ device: DeviceState }>('/api/device/refresh', { method: 'POST' }),
  getSelfcheck: () => request<SelfcheckResponse>('/api/selfcheck'),
  openRomDialog: () => request<{ path: string }>('/api/dialog/open-rom', { method: 'POST' }),
  selectFolderDialog: (initialDir?: string) =>
    request<{ path: string }>('/api/dialog/select-folder', {
      method: 'POST',
      body: JSON.stringify({ initial_dir: initialDir ?? '' }),
    }),
  setDataDir: (path: string) =>
    request<{ paths: DataPaths }>('/api/settings/data-dir', {
      method: 'POST',
      body: JSON.stringify({ path }),
    }),
  openFolder: (path?: string) =>
    request<{ ok: boolean; path: string }>('/api/dialog/open-folder', {
      method: 'POST',
      body: JSON.stringify({ path: path ?? '' }),
    }),
  inspectRom: (path: string) =>
    request<InspectResponse>('/api/package/inspect', {
      method: 'POST',
      body: JSON.stringify({ path }),
    }),
  startUnpack: (path: string, pruneOld = true) =>
    request<TaskInfo>('/api/package/unpack', {
      method: 'POST',
      body: JSON.stringify({ path, prune_old: pruneOld }),
    }),
  checkArb: (payload: Record<string, string> = {}) =>
    request<ArbCheckResponse>('/api/arb/check', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  dryRunFlash: (mode: string, partitions?: string[]) =>
    request<DryRunResponse>('/api/flash/dry-run', {
      method: 'POST',
      body: JSON.stringify({ mode, partitions }),
    }),
  executeFlash: (opts: { mode: string; wipe: boolean; confirmed: boolean; partitions?: string[] }) =>
    request<TaskInfo>('/api/flash/execute', {
      method: 'POST',
      body: JSON.stringify(opts),
    }),
  startBackup: (includeSuper = false) =>
    request<TaskInfo>('/api/backup/run', {
      method: 'POST',
      body: JSON.stringify({ include_super: includeSuper }),
    }),
  fetchManager: (source: string, channel: 'stable' | 'beta') =>
    request<TaskInfo>('/api/root/fetch-manager', {
      method: 'POST',
      body: JSON.stringify({ source, channel }),
    }),
  rebootDevice: (target: 'system' | 'bootloader' | 'fastboot' | 'recovery') =>
    request<{ ok: boolean; target: string }>('/api/device/reboot', {
      method: 'POST',
      body: JSON.stringify({ target }),
    }),
  diagnoseFbd: () => request<FbdDiagnoseResponse>('/api/fbd/diagnose', { method: 'POST' }),
  repairFbd: () => request<TaskInfo>('/api/fbd/repair', { method: 'POST' }),
  getUninstallInfo: () => request<UninstallInfoResponse>('/api/uninstall/info'),
  executeUninstall: (opts: {
    confirmed: boolean;
    remove_deb: boolean;
    remove_path_link: boolean;
    remove_config: boolean;
    remove_work: boolean;
    remove_root_work: boolean;
  }) =>
    request<TaskInfo>('/api/uninstall/execute', {
      method: 'POST',
      body: JSON.stringify(opts),
    }),
  cancelTask: () => request<{ cancelled: boolean }>('/api/tasks/cancel', { method: 'POST' }),
  subscribeEvents: (onEvent: (ev: Record<string, unknown>) => void): (() => void) => {
    const tok = encodeURIComponent(getToken());
    const es = new EventSource(`/api/events?token=${tok}`);
    es.onmessage = (msg) => {
      try {
        onEvent(JSON.parse(msg.data) as Record<string, unknown>);
      } catch {
        // ignore keepalive / malformed chunk
      }
    };
    return () => es.close();
  },
};

export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes >= 1 << 30) return `${(bytes / (1 << 30)).toFixed(2)} GB`;
  if (bytes >= 1 << 20) return `${(bytes / (1 << 20)).toFixed(1)} MB`;
  if (bytes >= 1 << 10) return `${(bytes / (1 << 10)).toFixed(1)} KB`;
  return `${bytes} B`;
}
