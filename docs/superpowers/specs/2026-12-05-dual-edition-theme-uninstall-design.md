# Lrom 双形态分发（.deb 桌面版 / 免安装 CLI 版）、暗亮双主题与安全卸载设计

> 日期：2026-12-05
> 范围：Lrom v0.10.x（仅面向一加 OnePlus 设备）

---

## 1. 背景与目标

Lrom 已经具备经过 510 项单元测试验证的一加线刷核心与现代 WebKitGTK 桌面界面，但当前发布形态与使用体验仍有三个需要收口的点：
1. **双形态分发清晰化**：明确区隔 **`.deb` 桌面版**（含现代前端 + 终端命令）与 **免安装终端 CLI 版**（零第三方依赖、纯 Python 标准库、解压即用），两者共用同一套核心刷机引擎。
2. **暗色 / 亮色双主题**：桌面端支持一键切换 Dark（默认 OLED 深邃暗色）与 Light（高对比一加工业亮色），并持久化记忆。
3. **安全一键卸载**：放弃一键安装（守住离线优先与不动用户系统包的原则），在桌面端与 CLI 提供透明、可控、绝不误删 `backups/` 的 Lrom 自身卸载能力。

### 非目标（Non-Goals）
- 不实现自动联网下载/安装 `adb`、`fastboot` 或修改系统 `apt` 源。
- 不将项目拆成两个独立 Git 仓库。
- 卸载流程绝不自动删除 `backups/`（含本机不可再生的 `ocdt` / `persist` / 基带字库备份），也绝不卸载系统全局的 `adb` / `fastboot` / `python3`。

### 反目标（Anti-Goals）
- 亮色主题下出现白字白底、边框消失或红牌拦截对比度不足。
- CLI 压缩包混入 `frontend/`、`node_modules/`、`src/lrom/desktop/` 或个人隐私路径。
- 卸载未经过显式二次确认就直接执行或误删工作区外路径。

---

## 2. 方案对比与决策（Approaches）

| 维度 | 选定方案 | 放弃的备选方案与原因 |
|---|---|---|
| **双形态组织** | **单仓共用核心 + 双构建脚本**（`packaging/deb/build_deb.sh` + `packaging/cli/build_cli_tarball.sh` + 统一入口 `packaging/build_release.sh`） | 拆成两套仓库：会导致 ARB 熔断、逻辑分区重建等高危核心分叉、维护成本翻倍。 |
| **双主题实现** | **顶层语义 CSS 变量**（`:root[data-theme="dark"\|"light"]`）驱动全部颜色与对比度，清理硬编码 `text-white` | 在每个 JSX 节点散写 `dark:...` 类：遗漏风险高、难以统一把控亮色对比度（≥4.5:1）。 |
| **一键卸载** | **共享核心模块 `core/uninstall.py`**，自动识别 `.deb` / `PATH+venv` / `免安装` 三种形态；桌面端经 `ConfirmModal`（输入 `UNINSTALL`）触发，`.deb` 卸载走系统原生 `pkexec apt-get purge -y lrom` | 直接删目录或写死 `sudo`：图形环境下无 TTY 无法输 `sudo` 密码，且无法区分安装形态。 |

---

## 3. 详细设计

### 3.1 双形态打包矩阵

| 形态 | 构建脚本 | 产物路径 | 包含内容 | 排除内容 |
|---|---|---|---|---|
| **`.deb` 桌面版** | `packaging/deb/build_deb.sh` | `dist/lrom_<ver>_all.deb` | `src/lrom/`（含 `desktop/static` 编译前端）、`/usr/bin/lrom`、`/usr/bin/lrom-desktop`、`.desktop`、SVG 图标 | `__pycache__`、测试、`frontend/node_modules` |
| **免安装终端 CLI 版** | `packaging/cli/build_cli_tarball.sh` | `dist/lrom-cli-<ver>.tar.gz` | `lrom`、`install.sh`、`uninstall.sh`、`README.md`、`LICENSE`、`src/lrom/`（仅 `core/device/tui/cli/ui`） | `src/lrom/desktop/`、`frontend/`、`packaging/`、`__pycache__` |
| **一键全量构建** | `packaging/build_release.sh` | 上述两者 + `dist/SHA256SUMS.txt` | 构建两个发行产物、执行 CLI 解压烟雾测试并生成校验和 | — |

CI（`.github/workflows/ci.yml`）同步验证 `.deb` 构建与 CLI 压缩包解压运行 `./lrom --help`。

### 3.2 暗色 / 亮色双主题设计令牌

- **状态与持久化**：`localStorage` 键 `lrom.ui.theme`（`"dark" | "light"`，默认 `"dark"`），挂载时同步写入 `document.documentElement.dataset.theme`。
- **顶栏入口**：在 `Shell.tsx` 顶栏右侧 `Aa 字体缩放` 左侧增加单按钮切换（暗色态显示 `Sun` 图标「亮色」，亮色态显示 `Moon` 图标「暗色」）。
- **核心对比度令牌表**：

| 语义令牌 | 暗色主题 (`dark`) | 亮色主题 (`light`) | 用途 |
|---|---|---|---|
| `--color-canvas` | `#090c12` | `#f3f6fb` | 应用画布背景 |
| `--color-sidebar` | `#0d111a` | `#ffffff` | 左侧栏与顶/底栏 |
| `--color-surface` | `#121824` | `#ffffff` | 主卡片表面 |
| `--color-surface-elevated` | `#171f2e` | `#eef2f7` | 次级按钮、表头、徽章底 |
| `--color-surface-hover` | `#1d2739` | `#e2e8f0` | 悬浮态 |
| `--color-border-subtle` | `#232d40` | `#dce3ee` | 常规分割线 |
| `--color-border-strong` | `#334155` | `#cbd5e1` | 输入框与按钮边框 |
| `--color-text-primary` | `#f1f5f9` | `#0f172a` | 主标题、正文数值 |
| `--color-text-secondary` | `#94a3b8` | `#475569` | 说明文本（亮色对比度 > 7:1） |
| `--color-text-muted` | `#64748b` | `#64748b` | 辅助标签（亮色对比度 ≥ 4.6:1） |
| `--color-brand` | `#eb0028` | `#d90025` | 一加红主按钮与激活条 |
| `--color-ok` / `warn` / `danger` / `info` | `#22c55e` / `#f59e0b` / `#ef4444` / `#38bdf8` | `#15803d` / `#b45309` / `#dc2626` / `#0284c7` | 状态色（亮色加深保证 ≥4.5:1 可读性） |
| `--color-danger-ink` / `--color-warn-ink` | `#fee2e2` / `#fef3c7` | `#7f1d1d` / `#78350f` | 警报条高对比正文色 |

- **组件清洗原则**：全站卡片标题、表格主键、正文按钮文字统一改为 `text-text-primary`，仅实心彩色按钮/徽章保留 `text-white`。

### 3.3 安全一键卸载（`core/uninstall.py` + 桌面端 + CLI）

1. **安装形态自动探测（`detect_install_info()`）**：
   - `deb`：当前包位于 `/usr/lib/lrom` 或 `dpkg-query -W -f='${Status}' lrom` 包含 `install ok installed`；
   - `path_venv`：`~/.local/bin/lrom` 软链或仓库 `.venv` 存在；
   - `portable`：纯源码/免安装解压运行。
2. **可选清理项（均带实时大小统计，默认保守勾选）**：
   - `.deb` 本体（仅 `deb` 形态可见，默认勾选）：调用 `pkexec apt-get purge -y lrom`（CLI 中使用 `sudo apt-get purge -y lrom`）；
   - PATH 软链与本地 `.venv`（仅 `path_venv` 形态可见，默认勾选）；
   - 用户配置 `~/.config/lrom`（默认勾选）；
   - 解包临时目录 `work/`（默认不勾选）；
   - Root 临时目录 `root-work/`（默认不勾选）。
3. **硬保护项**：
   - `backups/` 永远只做展示提醒（提示用户自行妥善保管 OCDT/字库备份），**后端代码层硬拒绝删除任何非白名单路径**。
4. **交互入口**：
   - **桌面端**：`ToolsPage` 底部新增「卸载 Lrom 工具箱」卡片，点击后弹出 `ConfirmModal`（必须输入 `UNINSTALL` 确认），通过 `POST /api/uninstall/execute` 异步执行并在底部控制台输出每步清理结果；
   - **CLI**：新增 `lrom uninstall` 子命令（支持 `--dry-run` 预演、交互确认与参数开关），复用 `core/uninstall.py`。

---

## 4. 验证标准

1. **双形态产物验证**：
   - `./packaging/build_release.sh` 成功产出 `dist/lrom_<ver>_all.deb` 与 `dist/lrom-cli-<ver>.tar.gz`；
   - CLI 压缩包中不含 `desktop/`、`frontend/`、`packaging/`，解压到 `/tmp` 可直接执行 `./lrom --help` 且零第三方依赖。
2. **主题验证**：
   - `frontend` 通过 `tsc --noEmit && vite build`；
   - 暗/亮主题下所有组件均使用语义色变量，无硬编码暗色正文导致的白字白底问题。
3. **卸载安全验证**：
   - `tests/unit/test_uninstall.py` 与 `tests/unit/test_desktop_api.py` 覆盖：未确认返回 400、选中目录按需清理、`backups/` 绝对不被删除、无个人隐私路径泄露。
   - 全量单元测试 100% 通过。
