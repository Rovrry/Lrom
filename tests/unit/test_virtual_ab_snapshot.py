"""Virtual A/B snapshot-update-status 清理与错误提示测试。"""

from __future__ import annotations

from lrom.core.flash import FlashExecutor, _recovery_hint
from lrom.core.payload import OpType
from lrom.core.plan import Phase, build_plan
from lrom.device.runner import FastbootRunner, RunResult

from .test_payload import make_manifest, make_op, make_partition, parse_manifest


class _SnapshotFakeFastboot:
    _FAIL_PATTERNS = FastbootRunner._FAIL_PATTERNS

    def __init__(self, snapshot_status: str):
        self.snapshot_status = snapshot_status
        self.calls: list[list[str]] = []

    def getvar(self, name: str) -> str:
        if name == "snapshot-update-status":
            return self.snapshot_status
        if name == "current-slot":
            return "a"
        return ""

    def run(self, *args, timeout=None) -> RunResult:
        self.calls.append(list(args))
        return RunResult(argv=list(args), exit_code=0, stdout="OKAY\nFinished.\n")

    def ok(self, result: RunResult) -> bool:
        return FastbootRunner.ok(self, result)

    def devices(self) -> list[str]:
        return ["FAKE"]

    def is_fastbootd(self) -> bool:
        return True


def _make_logical_plan(tmp_path):
    mf = parse_manifest(
        make_manifest([make_partition("system", [make_op(OpType.REPLACE_XZ, data_length=128)])])
    )
    plan = build_plan(mf, package_path="rom.zip", slot="a")
    (tmp_path / "system.img").write_bytes(b"\x00" * 4096)
    return plan


def test_recreate_cancels_snapshotted_virtual_ab(tmp_path):
    plan = _make_logical_plan(tmp_path)
    fb = _SnapshotFakeFastboot("snapshotted")
    notices: list[str] = []
    ex = FlashExecutor(
        plan,
        tmp_path,
        fb=fb,
        recreate_logical=True,
        fbd_only=True,
        on_notice=notices.append,
    )
    res = ex.run()
    assert res.ok
    assert ["snapshot-update", "cancel"] in fb.calls
    assert any("snapshot-update cancel" in n for n in notices)


def test_recreate_skips_cancel_when_snapshot_none(tmp_path):
    plan = _make_logical_plan(tmp_path)
    fb = _SnapshotFakeFastboot("none")
    ex = FlashExecutor(plan, tmp_path, fb=fb, recreate_logical=True, fbd_only=True)
    res = ex.run()
    assert res.ok
    assert ["snapshot-update", "cancel"] not in fb.calls


def test_recovery_hint_for_snapshotted_state():
    hint = _recovery_hint(
        "system",
        Phase.FASTBOOTD,
        "FAILED (remote: 'Erase of metadata is not allowed in snapshotted state')",
    )
    assert "fastboot snapshot-update cancel" in hint
