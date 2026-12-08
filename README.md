# Lrom

> **L**inux **rom** flashing toolkit — 面向一加（OnePlus）设备的 Linux 原生交互式线刷工具箱
>
> 专注把「包校验 → 全量备份 → ARB/9008 检查 → 预演 → 两阶段刷写 / 救砖 / Root」这条链路做对、做安全。

![status](https://img.shields.io/badge/status-beta-blue)
![target](https://img.shields.io/badge/device-OnePlus-red)
![license](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)
![platform](https://img.shields.io/badge/platform-Linux-informational)
![python](https://img.shields.io/badge/python-3.10%2B-blue)

---

## 简介

Lrom 是一个**零第三方依赖**（仅使用 Python 标准库）的 Linux 原生**一加（OnePlus）线刷工具箱**。它将刷机拆分为可审阅、可预演、可回退的步骤，默认启用安全防线，并**永不替用户自动重启设备**。

| 常见风险 | 传统脚本/工具 | Lrom |
|---|---|---|
| **增量包误刷** | 不做结构检查，解出残缺镜像直接刷 → 变砖 | 解析 `payload.bin` manifest，增量包**直接拒绝** |
| **机型不匹配** | 不校验或仅靠文件名判断 | 比对 `pre-device` 与 `product_name`，不匹配**硬阻止** |
| **ARB 降级熔断** | 仅提示甚至无提示 | 解析 `xbl_config` + 内置实测 ARB 机型表，降级**硬阻止** |
| **Virtual A/B 异常** | 直接刷写逻辑分区报扩容空间不足或快照冲突 | 强力重建自动检测 `snapshot-update-status` 并清理 `-cow` |

## 核心特性

- **一加全量 OTA 分析与解包** — 识别全量/增量 OTA、型号、版本、Android 版本与安全补丁，流式解包并校验 SHA-256
- **四档线刷与救砖** — 支持「普通线刷 / 强力线刷（重建逻辑分区）/ 回锁线刷（换槽洗双槽）/ 仅 FastbootD 救砖」及「修复 FastbootD」
- **全量备份与字库回读** — 默认全量备份实际分区（排除 `userdata`/`cache`）及主备 GPT + RawProgram XML（需 root），保护 `ocdt`/`persist`/`modemst` 等不可再生分区
- **ARB 防降级与 9008 提醒** — 结合 `xbl_config` 实测解析与社区实测机型表，降低黑砖风险
- **离线 Root 与回滚** — 校验 `init_boot` ramdisk、自动推导 KMI、支持 `ksud` 离线修补与原厂镜像留存回滚
- **Bootloader 管理与诊断** — 支持 BL 解锁、双槽一致性检查后的 BL 回锁，以及只读 FastbootD 救砖路径诊断
- **自适应终端界面** — 宽屏自动双列一屏显示，窄屏自动单列折排，中文宽字符精确对齐，非 TTY 自动退化纯文本
- **离线优先，零遥测** — 除 `fetch-manager` 下载开源 Root 管理器 APK 外，不发起任何网络请求

---

## 双形态分发选择

Lrom 共用同一套一加安全刷机核心，提供两种发行形态按需选择：

| 形态 | 发行产物 | 适用场景 | 依赖与卸载 |
|---|---|---|---|
| **Debian / Ubuntu 桌面版（`.deb`）** | `lrom_<ver>_all.deb` | 桌面图形界面（支持暗/亮双主题、字体缩放、原生文件选择、实时日志）+ 终端命令 | `sudo apt install ./lrom_*.deb` 自动配齐；支持应用内安全一键卸载或 `apt purge lrom` |
| **免安装终端 CLI 版（`.tar.gz`）** | `lrom-cli-<ver>.tar.gz` | 纯终端 / SSH / Arch / Fedora / 不想安装软件包的用户 | **零第三方依赖**（仅 Python 3.10+），解压即运行 `./lrom`，删目录即卸载 |

## 快速开始

### 形态一：安装 `.deb` 桌面版（推荐 Ubuntu / Debian 用户）

```bash
# 安装 .deb（自动补齐 python3-gi / WebKitGTK / adb / fastboot）
sudo apt install ./dist/lrom_0.10.2_all.deb

# 从应用菜单打开「Lrom 一加线刷工具箱」，或终端启动：
lrom-desktop        # 现代桌面图形界面（支持暗/亮主题与字体缩放）
lrom                # 零依赖终端交互菜单
```

### 形态二：免安装终端 CLI 版（零依赖，解压即用）

```bash
tar -xzf lrom-cli-0.10.2.tar.gz
cd lrom-cli-0.10.2
./lrom              # 交互式终端主菜单
./lrom devices      # 或直接使用 CLI 子命令
```

### 数据目录说明（`.deb` 桌面版 vs 免安装终端 CLI 版）

| 数据类型 | `.deb` 安装版（桌面 `lrom-desktop` 与系统 `lrom` 共用） | 免安装终端 CLI 版（保持当前目录自包含） |
|---|---|---|
| **统一根目录** | **使用者自定义目录**（首次启动在顶部通过原生文件夹选择器指定，也可随时更改或执行 `lrom data-dir <目录>`） | 当前解压目录 `./` |
| **解包镜像目录** | `<自定义目录>/work/` | `./work/`（`lrom unpack` 默认 `./unpacked/`） |
| **Root 管理器与原厂 `init_boot`** | `<自定义目录>/root-work/` | `./root-work/` |
| **设备分区与字库备份（永久保护）** | `<自定义目录>/backups/` | `./backups/` |
| **用户配置（自定义目录与上次包路径）** | `~/.config/lrom/config.json` | `~/.config/lrom/config.json`（不读取 `.deb` 自定义目录，互不干扰） |

> 两种形态均支持通过环境变量 `LROM_DATA_DIR=/你的大容量路径` 临时覆盖数据根目录（例如指向外接硬盘）。
> 无论使用桌面端还是 `lrom uninstall` 安全卸载，**`backups/` 均受硬保护，不会被自动删除**。

### 自行从源码一键构建双形态发布包

```bash
./packaging/build_release.sh
# 产物输出至：
#   dist/lrom_0.10.2_all.deb
#   dist/lrom-cli-0.10.2.tar.gz
#   dist/SHA256SUMS.txt
```

卸载方式：直接删除仓库目录即可，不在系统残留文件。

<details>
<summary>可选：把 <code>lrom</code> 加入系统 PATH（可在任意目录直接运行）</summary>

```bash
./install.sh        # 会交互确认
./uninstall.sh      # 卸载系统链接与虚拟环境
```
</details>

### 系统工具依赖

Linux 内核自带 Android USB 驱动，只需通过发行版仓库安装 `adb` 与 `fastboot`（**无需使用 `sudo` 运行 Lrom**）：

```bash
# Debian / Ubuntu
sudo apt install adb fastboot android-sdk-platform-tools-common

# Arch Linux
sudo pacman -S android-tools android-udev

# Fedora
sudo dnf install android-tools
```

> 建议使用 Google Platform-Tools 35.0+（旧版 `fastboot` 刷写 `super` 逻辑分区较慢且易超时）。安装后建议先运行自检：
> ```bash
> ./lrom selfcheck
> ```

---

## 命令一览

| 命令 | 说明 |
|---|---|
| `lrom` | 无参数进入交互式主菜单（宽屏双列 / 窄屏单列） |
| `lrom selfcheck` | 环境自检（Python / adb / fastboot / udev / 权限组 / adb server） |
| `lrom devices` | 检测当前连接的设备与模式（ADB / Fastboot / FastbootD） |
| `lrom inspect <包>` | 分析 ROM 包结构、分区清单与机型匹配校验 |
| `lrom backup` | 备份设备全部分区（排除 `userdata`/`cache`，需 root） |
| `lrom fulldump` | 字库备份：全分区 + 主/备 GPT + RawProgram XML（需 root） |
| `lrom unpack <包>` | 解包 `payload.bin` 分区镜像并校验摘要 |
| `lrom plan <包>` | 生成并导出可审阅的刷写计划（支持 JSON） |
| `lrom arb` | 读取包与设备 `xbl_config` ARB 值并交叉校验 |
| `lrom flash <包>` | 执行两阶段线刷（支持 `--dry-run` / `--wipe` / `--both-slots` / `--recreate-logical` / `--fbd-only`） |
| `lrom root` | 自动化修补并刷入 `init_boot` 获取 Root（离线流程，留存原厂备份） |
| `lrom fetch-manager` | 从 GitHub 官方 Release 下载 Root 管理器 APK（**唯一联网命令**，强制 HTTPS + SHA-256 校验） |
| `lrom unlock` / `lrom relock` | Bootloader 解锁 / 双槽校验后回锁 |
| `lrom uninstall` | 安全卸载 Lrom 本体/配置/临时缓存（永久保护 `backups/`） |

### 典型命令行流程

```bash
# 1. 分析一加全量 OTA 包
./lrom inspect ~/Downloads/rom.zip

# 2. 备份设备分区（需 root，强烈建议）
./lrom backup

# 3. 解包分区镜像
./lrom unpack ~/Downloads/rom.zip -o work/rom

# 4. 校验 ARB 防降级熔断
./lrom arb --images work/rom

# 5. 预演检查（不写入设备）
./lrom flash ~/Downloads/rom.zip --images work/rom --dry-run

# 6. 执行刷写（同版本/升级不加 --wipe；降级必须加 --wipe 清空 userdata）
./lrom flash ~/Downloads/rom.zip --images work/rom
```

---

## 一加专项安全机制

### 1. ARB 熔断防护（2026-12 社区实测同步）

部分一加机型在 ColorOS / OxygenOS 16 特定版本提高了 `xbl_config` 的 ARB 索引，降级刷入 ARB 更低的固件会触发硬件级熔断黑砖。

Lrom 结合「设备/包内 `xbl_config` 直接解析」与内置实测表（同步自 [Bartixxx32/OnePlus-antirollchecker](https://github.com/Bartixxx32/OnePlus-antirollchecker) 与多方社区交叉核查）提供兜底拦截：
- **已确认熔断表（硬拦截降级）**：一加 13 / 13T / 13s / 13R / 12、Ace 6 / Ace 5 / Ace 3 Pro、一加平板 Pro (Pad 2) / Pad 2 Pro / Pad 3（含 CN/IN/EU/GLO/NA 全区域型号）。
- **已实测未熔断表（防误伤）**：一加 16、一加 15 / 15R / 15T、Ace 5 Pro / Ace 6T / Ace 3 / Ace 3V、一加 12R / 11 / 11R、OnePlus Open、Nord 4 / 5 / 6。
- 在线实时查询参考：<https://oparb.pages.dev/>

### 2. `--both-slots` 与 Virtual A/B 逻辑分区约束

- `--both-slots` **仅作用于物理分区**（`boot` / `vbmeta` / `dtbo` 等）。位于 `super` 内的逻辑分区（`system` / `vendor` / `odm` / `my_*` 等）双槽共用同一物理空间，Lrom 在代码层禁止逻辑分区双槽刷写，防止触发 `Not enough space to resize partition`。
- 强力重建逻辑分区前会自动检查 `fastboot getvar snapshot-update-status`，若存在未合并的 Virtual A/B 快照（`snapshotted` / `merging`），先执行 `fastboot snapshot-update cancel` 清理挂起状态。

### 3. 永不自动重启 & 降级清数据提醒

刷写完成后 Lrom 不会自动重启设备，重启决策权由用户掌握：
- **跨版本降级 / 救砖**：必须在首次开机前清空用户数据（`lrom flash --wipe` 或手动 `fastboot -w` / Recovery 格式化 data 分区），避免 FBE 密钥不兼容卡开机。
- **同版本重刷或正常升级**：无需清空数据，确认无误后手动执行 `fastboot reboot`。

### 4. 联网边界

除 `fetch-manager` 外不发起任何网络请求。`fetch-manager` 仅允许 HTTPS 访问 `api.github.com` / `github.com` / `objects.githubusercontent.com`，下载后强制核验 SHA-256，绝不执行远程代码，零遥测。

---

## 工程结构

```text
Lrom/
├── lrom                    # 零依赖终端启动脚本
├── lrom-desktop            # 本地桌面图形界面启动脚本
├── install.sh              # 可选：加入用户 PATH
├── uninstall.sh            # 卸载 PATH 链接与本地环境
├── pyproject.toml          # Python 工程元数据与 pytest / ruff 配置
├── frontend/               # 现代桌面前端（Vite + React 19 + TypeScript + Tailwind v4 + Phosphor Icons）
├── packaging/
│   └── deb/                # 标准 Debian 打包工程（build_deb.sh / control.in / lrom.desktop / lrom.svg）
├── src/lrom/
│   ├── desktop/            # 桌面本地 API / SSE 任务流与 GTK3+WebKitGTK 原生窗口壳
│   ├── ui.py               # 终端统一渲染与纯标准库排版组件
│   ├── cli.py              # CLI 子命令入口
│   ├── tui/                # 终端双列/单列交互界面
│   ├── core/               # payload / package / plan / flash / arb / edl / backup / root / unlock / relock
│   └── device/             # discover / runner / monitor / selfcheck / tools
├── tests/unit/             # 全离线单元测试套件（不触碰真实设备）
└── docs/                   # 技术报告与社区证据链调研文档
```

---

## 开发与测试

```bash
# 运行全部单元测试（无需连接真机）
pytest tests/unit -q

# 或使用 uv 零污染运行
uv run --with pytest pytest tests/unit -q
```

相关技术资料与社区证据链见：
- [docs/research/oneplus-community-evidence-2026.md](docs/research/oneplus-community-evidence-2026.md) — 2026 一加社区多源证据链核查汇总
- [docs/ARB-实验报告.md](docs/ARB-实验报告.md) — ARB 熔断只读对照分析
- [docs/ROOT-IMPLEMENTATION.md](docs/ROOT-IMPLEMENTATION.md) — 离线 Root 实现说明
- [CHANGELOG.md](CHANGELOG.md) — 版本变更记录

---

## 安全免责声明

**刷机存在变砖、丢失数据与影响保修的风险。** 操作前请务必做好数据与关键分区备份（尤其是 `ocdt` / `persist` / 基带分区），核对机型与 ARB 状态，并优先通过 `--dry-run` 预演检查。本软件按 [GPL-3.0-or-later](LICENSE) 协议“按现状”提供，开发者不对任何设备损坏承担责任。

## 致谢

- Payload 解析遵循 AOSP [update_metadata.proto](https://android.googlesource.com/platform/system/update_engine/) 规范。
- ARB 机型实测数据参考并交叉核验自 [OnePlus-antirollchecker](https://github.com/Bartixxx32/OnePlus-antirollchecker)。
- 功能流程设计参考了一加刷机社区与开源工具箱的公开实践经验，代码为完全独立实现。
