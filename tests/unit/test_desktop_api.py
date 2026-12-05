"""桌面端本地 HTTP/SSE 服务、令牌鉴权与防误触保护单元测试（不依赖 GTK 显示器）。"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

from lrom.desktop.server import DesktopBackend, start_desktop_server


def _http_req(url: str, *, method: str = "GET", token: str | None = None, body: dict | None = None):
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["X-Lrom-Token"] = token
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8")


def test_index_injects_token_and_api_enforces_auth(tmp_path):
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text(
        "<!doctype html><html><head><title>Lrom</title></head><body>ok</body></html>",
        encoding="utf-8",
    )

    backend = DesktopBackend(start_monitor=False)
    httpd, port = start_desktop_server(backend, static_dir=static_dir)
    base = f"http://127.0.0.1:{port}"
    try:
        code, html = _http_req(f"{base}/")
        assert code == 200
        m = re.search(r'<meta name="lrom-token" content="([^"]+)">', html)
        assert m and m.group(1) == backend.token

        # 无 token 必须 403
        code, _ = _http_req(f"{base}/api/state")
        assert code == 403

        # 错误 token 必须 403
        code, _ = _http_req(f"{base}/api/state", token="wrong-token")
        assert code == 403

        # 正确 token 返回状态
        code, raw = _http_req(f"{base}/api/state", token=backend.token)
        assert code == 200
        data = json.loads(raw)
        assert "version" in data
        assert data["device"]["present"] is False
    finally:
        httpd.shutdown()
        backend.close()


def test_arb_endpoint_blocks_pad3_downgrade_and_allows_oneplus_16(tmp_path):
    backend = DesktopBackend(start_monitor=False)
    httpd, port = start_desktop_server(backend, static_dir=tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        code, raw = _http_req(
            f"{base}/api/arb/check",
            method="POST",
            token=backend.token,
            body={
                "model_code": "OPD2415",
                "device_version": "OPD2415_16.0.5.700(EX01)",
                "package_version": "OPD2415_16.0.2.400(EX01)",
            },
        )
        assert code == 200
        data = json.loads(raw)
        assert data["arb"]["risk"] == "block"
        assert data["arb"]["blocks"] is True

        code, raw = _http_req(
            f"{base}/api/arb/check",
            method="POST",
            token=backend.token,
            body={
                "model_code": "PYB110",
                "device_version": "PYB110_17.0.2.301(CN01)",
                "package_version": "PYB110_17.0.1.201(CN01)",
            },
        )
        assert code == 200
        data = json.loads(raw)
        assert data["arb"]["risk"] == "safe"
        assert data["arb"]["blocks"] is False
    finally:
        httpd.shutdown()
        backend.close()


def test_flash_execute_requires_explicit_confirmation(tmp_path):
    backend = DesktopBackend(start_monitor=False)
    httpd, port = start_desktop_server(backend, static_dir=tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        code, raw = _http_req(
            f"{base}/api/flash/execute",
            method="POST",
            token=backend.token,
            body={"mode": "normal", "wipe": False, "confirmed": False},
        )
        assert code == 400
        assert "二次确认" in json.loads(raw)["error"]
    finally:
        httpd.shutdown()
        backend.close()


def test_task_manager_runs_and_records_logs():
    backend = DesktopBackend(start_monitor=False)
    try:
        rec = backend.tasks.start(
            "demo",
            "示例任务",
            lambda ctx: (ctx.set_progress(0.5, "半程"), ctx.log("完成一步", "ok"), {"ok": True})[-1],
        )
        for _ in range(50):
            info = backend.tasks.get_task(rec.id)
            if info and info["status"] != "running":
                break
            time.sleep(0.02)
        info = backend.tasks.get_task(rec.id)
        assert info is not None
        assert info["status"] == "ok"
        assert info["progress"] == 1.0
        assert any("完成一步" in item["text"] for item in info["logs"])
    finally:
        backend.close()


def test_inspect_rom_and_flash_block_on_device_model_mismatch(tmp_path, monkeypatch):
    """当前连接设备与 ROM 包机型不匹配时，inspect 结论与 flash 执行必须硬阻止。"""
    import types

    from lrom.core.package import PackageInfo, PackageKind, Verdict

    fake_pkg = tmp_path / "PLK110_16.0.0.208.zip"
    fake_pkg.write_bytes(b"PK\x03\x04")
    (tmp_path / "boot.img").write_bytes(b"img")

    fake_info = PackageInfo(
        path=fake_pkg,
        kind=PackageKind.OTA_FULL,
        verdict=Verdict.FLASHABLE,
        product_name="PLK110",
        pre_device="OP60FFL1",
        version_name="PLK110_16.0.0.208(CN01)",
        android_version="16",
        manifest=types.SimpleNamespace(block_size=4096, partitions=[]),
    )

    import lrom.desktop.server as srv

    monkeypatch.setattr(srv, "inspect_package", lambda p: fake_info)

    backend = DesktopBackend(start_monitor=False)
    backend.mon = types.SimpleNamespace(
        snapshot=types.SimpleNamespace(
            present=True,
            mode="adb",
            serial="FAKE",
            model="OPD2404",
            codename="OP5D77L1",
            slot="a",
            build_id="OPD2404_16.0.5.1201(CN01)",
            android_version="16",
            locked="0",
        )
    )
    backend.sess.package = fake_pkg
    backend.sess.package_info = lambda: fake_info
    monkeypatch.setattr(type(backend.sess), "unpacked", property(lambda self: True))
    monkeypatch.setattr(type(backend.sess), "image_dir", property(lambda self: tmp_path))

    try:
        res = backend.inspect_rom(str(fake_pkg))
        assert res["device_blocked"] is True
        assert res["package_flashable"] is True
        assert res["flashable"] is False
        assert "型号不匹配" in res["verdict"]
        assert any(m["severity"] == "阻止" for m in res["device_match"])

        try:
            backend.start_flash({"mode": "normal", "wipe": False, "confirmed": True})
            assert False, "型号不匹配应当硬阻止刷写"
        except ValueError as exc:
            assert "型号不匹配" in str(exc)
    finally:
        backend.mon = None
        backend.close()


def test_uninstall_endpoints_require_confirmation_and_expose_protected_backups(tmp_path):
    backend = DesktopBackend(start_monitor=False)
    httpd, port = start_desktop_server(backend, static_dir=tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        code, raw = _http_req(f"{base}/api/uninstall/info", token=backend.token)
        assert code == 200
        info = json.loads(raw)
        assert info["mode"] in ("deb", "path_venv", "portable")
        assert info["protected_backups"]["protected"] is True

        # 未经确认必须返回 400
        code, raw = _http_req(
            f"{base}/api/uninstall/execute",
            method="POST",
            token=backend.token,
            body={"confirmed": False, "remove_config": True},
        )
        assert code == 400
        assert "二次确认" in json.loads(raw)["error"]
    finally:
        httpd.shutdown()
        backend.close()


def test_desktop_requires_and_saves_custom_data_dir(tmp_path, monkeypatch):
    """桌面端未设置自定义目录时拦截写入任务，设置后自动建目录并同步三类路径。"""
    from lrom.device import tools

    cfg_file = tmp_path / "cfg" / "config.json"
    monkeypatch.setattr(tools, "CONFIG_PATH", cfg_file)
    monkeypatch.delenv("LROM_DATA_DIR", raising=False)

    chosen = tmp_path / "user_lrom_space"
    backend = DesktopBackend(
        start_monitor=False,
        folder_dialog_cb=lambda _title, _init: str(chosen),
    )
    httpd, port = start_desktop_server(backend, static_dir=tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        # 初始未配置，绝不静默创建目录
        code, raw = _http_req(f"{base}/api/state", token=backend.token)
        assert code == 200
        state = json.loads(raw)
        assert state["paths"]["configured"] is False
        assert state["paths"]["data_dir"] == ""

        # 未配置前，下载/解包/备份必须明确拦截提示
        for ep, payload in (
            ("/api/package/unpack", {"path": "/tmp/fake.zip"}),
            ("/api/backup/run", {"include_super": False}),
            ("/api/root/fetch-manager", {"source": "ksu", "channel": "stable"}),
        ):
            code, raw = _http_req(f"{base}{ep}", method="POST", token=backend.token, body=payload)
            assert code == 400
            assert "自定义数据目录" in json.loads(raw)["error"]

        # 原生目录选择器返回路径
        code, raw = _http_req(
            f"{base}/api/dialog/select-folder", method="POST", token=backend.token, body={}
        )
        assert code == 200
        assert json.loads(raw)["path"] == str(chosen)

        # 保存自定义目录
        code, raw = _http_req(
            f"{base}/api/settings/data-dir",
            method="POST",
            token=backend.token,
            body={"path": str(chosen)},
        )
        assert code == 200
        paths = json.loads(raw)["paths"]
        assert paths["configured"] is True
        assert paths["data_dir"] == str(chosen)
        assert paths["work_dir"] == str(chosen / "work")
        assert paths["root_work_dir"] == str(chosen / "root-work")
        assert paths["backups_dir"] == str(chosen / "backups")
        assert (chosen / "work").is_dir()
        assert (chosen / "root-work").is_dir()
        assert (chosen / "backups").is_dir()
        assert backend.sess.work_dir == chosen / "work"
    finally:
        httpd.shutdown()
        backend.close()
