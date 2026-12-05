"""安全卸载核心测试（确保只删所选白名单路径，且永远保护 backups/）。"""

from __future__ import annotations

from lrom.core.uninstall import (
    UninstallOptions,
    detect_install_info,
    execute_uninstall,
)


def _setup_fake_env(tmp_path):
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    cfg = home / ".config" / "lrom"
    bin_dir = home / ".local" / "bin"
    for d in (
        repo / "work",
        repo / "root-work",
        repo / "backups" / "OPD2404_20261205",
        repo / ".venv",
        cfg,
        bin_dir,
    ):
        d.mkdir(parents=True)

    (cfg / "config.json").write_text('{"work_dir":"work"}', encoding="utf-8")
    (repo / "work" / "boot.img").write_bytes(b"1234")
    (repo / "root-work" / "init_boot.img").write_bytes(b"5678")
    (repo / "backups" / "OPD2404_20261205" / "ocdt.img").write_bytes(b"PRECIOUS_OCDT")
    link = bin_dir / "lrom"
    link.symlink_to(repo / "lrom")
    return repo, home, cfg, link


def test_detect_install_info_modes(tmp_path):
    repo, home, cfg, link = _setup_fake_env(tmp_path)

    info_deb = detect_install_info(
        repo_root=repo, home_dir=home, config_dir=cfg, deb_installed_override=True
    )
    assert info_deb.mode == "deb"
    assert info_deb.deb_installed is True
    assert info_deb.protected_backups is not None
    assert info_deb.protected_backups.protected is True
    assert info_deb.protected_backups.exists is True

    info_path = detect_install_info(
        repo_root=repo, home_dir=home, config_dir=cfg, deb_installed_override=False
    )
    assert info_path.mode == "path_venv"

    link.unlink()
    (repo / ".venv").rmdir()
    info_port = detect_install_info(
        repo_root=repo, home_dir=home, config_dir=cfg, deb_installed_override=False
    )
    assert info_port.mode == "portable"


def test_execute_uninstall_protects_backups_and_respects_selection(tmp_path):
    repo, home, cfg, link = _setup_fake_env(tmp_path)
    ocdt = repo / "backups" / "OPD2404_20261205" / "ocdt.img"

    res = execute_uninstall(
        UninstallOptions(
            remove_deb=False,
            remove_path_link=True,
            remove_config=True,
            remove_work=True,
            remove_root_work=False,
            dry_run=False,
        ),
        repo_root=repo,
        home_dir=home,
        config_dir=cfg,
        deb_installed_override=False,
    )
    assert res.ok is True
    assert not link.exists() and not link.is_symlink()
    assert not (repo / ".venv").exists()
    assert not cfg.exists()
    assert not (repo / "work").exists()
    # 未勾选的 root-work 必须保留
    assert (repo / "root-work").exists()
    # backups 永久受保护，绝不被删除
    assert ocdt.exists()
    assert ocdt.read_bytes() == b"PRECIOUS_OCDT"


def test_execute_uninstall_dry_run_deletes_nothing(tmp_path):
    repo, home, cfg, link = _setup_fake_env(tmp_path)

    res = execute_uninstall(
        UninstallOptions(
            remove_deb=True,
            remove_path_link=True,
            remove_config=True,
            remove_work=True,
            remove_root_work=True,
            dry_run=True,
        ),
        repo_root=repo,
        home_dir=home,
        config_dir=cfg,
        deb_installed_override=True,
    )
    assert res.ok is True
    assert link.is_symlink()
    assert cfg.exists()
    assert (repo / "work").exists()
    assert (repo / "root-work").exists()
    assert any("apt-get purge" in n for n in res.notes)


def test_default_dir_uses_xdg_for_deb_and_env_override(monkeypatch, tmp_path):
    from lrom.device import tools

    # LROM_DATA_DIR 优先级最高
    custom = tmp_path / "ext_drive"
    monkeypatch.setenv("LROM_DATA_DIR", str(custom))
    assert tools.default_dir("work") == custom / "work"
    assert tools.default_dir("root-work") == custom / "root-work"
    assert tools.default_dir("backups") == custom / "backups"

    # .deb 安装形态走 XDG_DATA_HOME/lrom
    monkeypatch.delenv("LROM_DATA_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg_share"))
    monkeypatch.setattr(tools, "is_system_deb_install", lambda: True)
    assert tools.default_dir("work") == tmp_path / "xdg_share" / "lrom" / "work"
    assert tools.default_dir("root-work") == tmp_path / "xdg_share" / "lrom" / "root-work"
    assert tools.default_dir("backups") == tmp_path / "xdg_share" / "lrom" / "backups"

    # 免安装便携版保持相对路径自包含
    monkeypatch.setattr(tools, "is_system_deb_install", lambda: False)
    assert tools.default_dir("work").as_posix() == "work"
