"""外部工具的路径解析。

Lrom 不捆绑 adb/fastboot，而是从系统 PATH 或用户配置中查找。
这样可以走发行版仓库、自动获得安全更新。

优先级：
  1. 环境变量 LROM_ADB / LROM_FASTBOOT
  2. 配置文件 ~/.config/lrom/config.json 的 tools 字段
  3. 系统 PATH
  4. 常见绝对路径（/usr/lib/android-sdk/platform-tools/ 等）
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

CONFIG_PATH = Path(
    os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
) / "lrom" / "config.json"


def is_system_deb_install() -> bool:
    """判断当前是否从 Debian 软件包（/usr/lib/lrom）运行。"""
    return Path(__file__).resolve().as_posix().startswith("/usr/lib/lrom/")


def get_configured_data_dir() -> Path | None:
    """读取用户在 ~/.config/lrom/config.json 中设置的统一自定义数据目录（仅绝对路径有效）。"""
    val = load_config().get("data_dir")
    if not isinstance(val, str) or not val.strip():
        return None
    p = Path(val.strip()).expanduser()
    return p if p.is_absolute() else None


def set_configured_data_dir(raw_path: str | Path) -> Path:
    """校验并保存 .deb / 桌面版的统一自定义数据目录，并创建 work / root-work / backups 子目录。"""
    text = str(raw_path).strip().strip("'\"")
    if not text:
        raise ValueError("数据目录路径不能为空")
    target = Path(text).expanduser()
    if not target.is_absolute():
        raise ValueError("请输入绝对路径（例如 /home/你的用户名/Lrom）")
    if target.exists() and not target.is_dir():
        raise ValueError(f"路径已存在但不是目录：{target}")
    try:
        target.mkdir(parents=True, exist_ok=True)
        for sub in ("work", "root-work", "backups"):
            (target / sub).mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"无法创建或写入数据目录 {target}：{exc}") from exc

    cfg = load_config()
    cfg["data_dir"] = str(target)
    # 统一由 data_dir 管理三类目录，清理历史残留的单独 work_dir 避免冲突
    cfg.pop("work_dir", None)
    save_config(cfg)
    return target


def default_data_root(*, desktop_mode: bool = False) -> Path | None:
    """返回统一数据根目录。

    优先级：
      1. 环境变量 ``LROM_DATA_DIR``（任意形态均可显式覆盖）
      2. ``.deb`` 安装形态或桌面 GUI 形态：读取用户自定义目录 ``config.json["data_dir"]``；
         未配置时返回 None（由桌面端引导用户选择目录，绝不静默写入隐藏路径）
      3. 免安装终端 CLI 版（非 .deb 且非桌面模式）：返回 None（完全保持当前目录相对路径原样）
    """
    if env_dir := os.environ.get("LROM_DATA_DIR"):
        return Path(env_dir).expanduser()
    if is_system_deb_install() or desktop_mode:
        return get_configured_data_dir()
    return None


def default_dir(name: str, *, desktop_mode: bool = False) -> Path:
    """获取 ``work`` / ``backups`` / ``root-work`` 的目录。"""
    root = default_data_root(desktop_mode=desktop_mode)
    return (root / name) if root is not None else Path(name)


def ensure_data_dirs(*, desktop_mode: bool = False) -> Path | None:
    """当已配置统一自定义目录或 LROM_DATA_DIR 时，确保 work / root-work / backups 存在。"""
    root = default_data_root(desktop_mode=desktop_mode)
    if root is None:
        return None
    for sub in ("work", "root-work", "backups"):
        try:
            (root / sub).mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    return root

_FALLBACK_DIRS = (
    "/usr/lib/android-sdk/platform-tools",
    "/usr/local/lib/android-sdk/platform-tools",
    "/opt/android-sdk/platform-tools",
    str(Path.home() / "Android/Sdk/platform-tools"),
)


class ToolNotFoundError(Exception):
    """所需外部工具不存在。"""

    def __init__(self, name: str) -> None:
        self.name = name
        hints = {
            "adb": "Debian/Ubuntu: apt install adb     Arch: pacman -S android-tools",
            "fastboot": "Debian/Ubuntu: apt install fastboot   Arch: pacman -S android-tools",
        }
        hint = hints.get(name, "")
        super().__init__(
            f"未找到命令 {name}。{hint}\n"
            f"也可以用环境变量指定：LROM_{name.upper()}=/path/to/{name}"
            f"\n或写入配置：{CONFIG_PATH}"
        )


def load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_config(config: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def tool_env(name: str) -> dict[str, str]:
    """返回该工具需要的额外环境变量（如非标准安装的 LD_LIBRARY_PATH）。

    配置示例：
        {"tools": {"adb": "/opt/pt/adb"},
         "tool_env": {"adb": {"LD_LIBRARY_PATH": "/opt/pt/lib"}}}
    """
    return dict(load_config().get("tool_env", {}).get(name, {}))


def default_adb_port() -> int | None:
    """配置里指定的 adb server 端口（可避免与系统 adb 版本冲突）。"""
    port = load_config().get("adb_server_port")
    return int(port) if port else None


def find_tool(name: str) -> str:
    """查找外部工具的可执行文件路径。"""
    env_key = f"LROM_{name.upper()}"
    if val := os.environ.get(env_key):
        if Path(val).is_file():
            return val
        raise ToolNotFoundError(name)

    tools = load_config().get("tools", {})
    if val := tools.get(name):
        if Path(val).is_file():
            return val

    if found := shutil.which(name):
        return found

    for d in _FALLBACK_DIRS:
        candidate = Path(d) / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)

    raise ToolNotFoundError(name)
