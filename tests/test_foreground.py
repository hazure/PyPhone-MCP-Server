"""read_foreground / control_foreground 契约测试。

所有 su 调用一律 mock subprocess.run，禁止真实执行。
"""

import subprocess
import time

import pytest

from src.core import approval
from src.core import foreground as fg_mod
from src.core.errors import ToolError
from src.core.security import assert_foreground_matches, assert_package_allowed
from src.tools import control_foreground as control_mod
from src.tools import read_foreground as read_mod

SAMPLE_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<hierarchy rotation="0">'
    '<node text="Hello" resource-id="com.demo:id/title" '
    'bounds="[0,0][100,50]" class="android.widget.TextView"/>'
    '<node text="" resource-id="com.demo:id/btn" '
    'bounds="[0,50][100,100]" class="android.widget.Button"/>'
    "</hierarchy>"
)

SAMPLE_DUMPSYS = (
    "  mCurrentFocus=Window{1a2b3c u0 com.demo/com.demo.MainActivity}\n"
    "  mFocusedApp=ActivityRecord{4d5e6f u0 com.demo/com.demo.MainActivity t42}\n"
)


class FakeCompleted:
    def __init__(self, stdout: str = "", returncode: int = 0, stderr: str = "") -> None:
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


@pytest.fixture(autouse=True)
def _reset_gate():
    approval.gate.reset()
    yield
    approval.gate.reset()


def _patch_run(monkeypatch, outputs):
    """按调用顺序返回 outputs 中的 stdout；记录每次调用的 argv。"""
    calls = []
    queue = list(outputs)

    def fake_run(argv, **kwargs):
        calls.append({"argv": argv, "kwargs": kwargs})
        out = queue.pop(0) if queue else ""
        return FakeCompleted(stdout=out)

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


# ---------- run_su ----------

def test_run_su_rejects_non_tuple():
    with pytest.raises(TypeError):
        fg_mod.run_su("dumpsys window", 5.0)


def test_run_su_rejects_empty_tuple():
    with pytest.raises(ToolError) as exc:
        fg_mod.run_su((), 5.0)
    assert exc.value.code == "su_empty_command"


def test_run_su_quotes_arguments(monkeypatch):
    calls = _patch_run(monkeypatch, ["ok"])
    fg_mod.run_su(("input", "tap", "10 20; rm -rf /", "x"), 5.0)
    argv = calls[0]["argv"]
    assert argv[0] == "su"
    assert argv[1] == "-c"
    # 含空格与分号的参数必须被 shlex.quote 包裹成字面量
    assert "'10 20; rm -rf /'" in argv[2]
    assert argv[2].startswith("input tap ")


def test_run_su_raises_on_nonzero_exit(monkeypatch):
    def fake_run(argv, **kwargs):
        return FakeCompleted(stdout="", returncode=1, stderr="permission denied")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ToolError) as exc:
        fg_mod.run_su(("dumpsys", "window"), 5.0)
    assert exc.value.code == "su_failed"


def test_run_su_raises_on_timeout(monkeypatch):
    def fake_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd=argv, timeout=kwargs.get("timeout", 0))

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ToolError) as exc:
        fg_mod.run_su(("dumpsys", "window"), 5.0)
    assert exc.value.code == "su_timeout"


def test_run_su_raises_when_su_missing(monkeypatch):
    def fake_run(argv, **kwargs):
        raise FileNotFoundError("su")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ToolError) as exc:
        fg_mod.run_su(("dumpsys", "window"), 5.0)
    assert exc.value.code == "su_not_found"


# ---------- read_foreground ----------

def test_parse_ui_xml_nodes():
    nodes, truncated = read_mod.parse_ui_xml(SAMPLE_XML)
    assert len(nodes) == 2
    assert truncated is False
    assert nodes[0]["text"] == "Hello"
    assert nodes[0]["resource_id"] == "com.demo:id/title"
    assert nodes[0]["bounds"] == "[0,0][100,50]"
    assert nodes[0]["class"] == "android.widget.TextView"


def test_parse_ui_xml_truncates():
    nodes, truncated = read_mod.parse_ui_xml(SAMPLE_XML, max_nodes=1)
    assert len(nodes) == 1
    assert truncated is True


def test_parse_ui_xml_missing():
    with pytest.raises(ToolError) as exc:
        read_mod.parse_ui_xml("no xml here")
    assert exc.value.code == "xml_not_found"


def test_read_foreground_makes_three_su_calls(monkeypatch):
    calls = _patch_run(monkeypatch, [SAMPLE_DUMPSYS, "", SAMPLE_XML])
    res = read_mod.read_foreground()

    assert res["status"] == "success"
    assert res["package"] == "com.demo"
    assert res["activity"] == "com.demo.MainActivity"
    assert len(res["nodes"]) == 2
    assert res["truncated"] is False

    assert len(calls) == 3
    assert calls[0]["argv"] == ["su", "-c", "dumpsys window"]
    assert calls[1]["argv"] == [
        "su",
        "-c",
        "uiautomator dump /data/local/tmp/ui.xml",
    ]
    assert calls[2]["argv"] == ["su", "-c", "cat /data/local/tmp/ui.xml"]


def test_read_foreground_surfaces_su_failure(monkeypatch):
    def fake_run(argv, **kwargs):
        return FakeCompleted(stdout="", returncode=1, stderr="su denied")

    monkeypatch.setattr(subprocess, "run", fake_run)
    res = read_mod.read_foreground()
    assert res["status"] == "error"
    assert res["error"] == "su_failed"


# ---------- control_foreground ----------

def test_control_rejects_when_allowed_package_empty(monkeypatch):
    monkeypatch.setattr(control_mod, "assert_package_allowed", assert_package_allowed)
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "")
    res = control_mod.control_foreground("com.demo", "tap", 10, 20)
    assert res["status"] == "error"
    assert res["error"] == "package_not_configured"


def test_control_rejects_package_not_in_whitelist(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.allowed")
    res = control_mod.control_foreground("com.other", "tap", 10, 20)
    assert res["status"] == "error"
    assert res["error"] == "package_not_allowed"


def test_control_rejects_unsupported_action(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    res = control_mod.control_foreground("com.demo", "swipe", 10, 20)
    assert res["status"] == "error"
    assert res["error"] == "action_unsupported"


def test_control_returns_pending_without_token(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    res = control_mod.control_foreground("com.demo", "tap", 10, 20)
    assert res["status"] == "pending"
    assert isinstance(res["token"], str) and len(res["token"]) > 20
    assert res["expires_in_seconds"] == approval.gate.ttl
    assert res["issued_at"] <= time.time()
    assert res["payload"] == {"x": 10, "y": 20}


def test_control_token_reuse_rejected(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    monkeypatch.setattr(control_mod, "assert_foreground_matches", lambda pkg: None)
    _patch_run(monkeypatch, ["", ""])

    pending = control_mod.control_foreground("com.demo", "tap", 10, 20)
    token = pending["token"]

    first = control_mod.control_foreground("com.demo", "tap", 10, 20, token=token)
    assert first["status"] == "executed"

    second = control_mod.control_foreground("com.demo", "tap", 10, 20, token=token)
    assert second["status"] == "error"
    assert second["error"] == "token_used"


def test_control_token_expired_rejected(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    monkeypatch.setattr(approval, "gate", approval.ApprovalGate(ttl_seconds=0.01))

    pending = control_mod.control_foreground("com.demo", "tap", 10, 20)
    time.sleep(0.05)
    res = control_mod.control_foreground("com.demo", "tap", 10, 20, token=pending["token"])
    assert res["status"] == "error"
    assert res["error"] == "token_expired"


def test_control_token_unknown_rejected(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    res = control_mod.control_foreground("com.demo", "tap", 10, 20, token="bogus")
    assert res["status"] == "error"
    assert res["error"] == "token_unknown"


def test_control_token_payload_mismatch_rejected(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    pending = control_mod.control_foreground("com.demo", "tap", 10, 20)
    res = control_mod.control_foreground("com.demo", "tap", 99, 99, token=pending["token"])
    assert res["status"] == "error"
    assert res["error"] == "token_payload_mismatch"


def test_control_foreground_mismatch_rejected(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    monkeypatch.setattr(
        control_mod,
        "assert_foreground_matches",
        lambda pkg: (_ for _ in ()).throw(
            ToolError("前台包名与白名单不一致", code="foreground_mismatch")
        ),
    )
    pending = control_mod.control_foreground("com.demo", "tap", 10, 20)
    res = control_mod.control_foreground("com.demo", "tap", 10, 20, token=pending["token"])
    assert res["status"] == "error"
    assert res["error"] == "foreground_mismatch"


def test_control_executes_tap_with_mocks(monkeypatch):
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "com.demo")
    monkeypatch.setattr(control_mod, "assert_foreground_matches", lambda pkg: None)
    calls = _patch_run(monkeypatch, [""])

    pending = control_mod.control_foreground("com.demo", "tap", 10, 20)
    res = control_mod.control_foreground("com.demo", "tap", 10, 20, token=pending["token"])
    assert res["status"] == "executed"
    assert len(calls) == 1
    assert calls[0]["argv"] == ["su", "-c", "input tap 10 20"]


def test_control_blocked_when_allowed_package_empty_does_not_touch_su(monkeypatch):
    """ALLOWED_PACKAGE 为空时在步骤 a 即拒，绝不触碰 su。"""
    monkeypatch.setattr("src.core.security.ALLOWED_PACKAGE", "")
    calls = _patch_run(monkeypatch, [])

    res = control_mod.control_foreground("com.demo", "tap", 10, 20)
    assert res["status"] == "error"
    assert res["error"] == "package_not_configured"
    assert calls == []


# ---------- approval gate ----------

def test_gate_single_use():
    gate = approval.ApprovalGate(ttl_seconds=60)
    issued = gate.issue_token("com.demo", "tap", {"x": 1, "y": 2})
    assert issued["expires_in_seconds"] == 60
    record = gate.consume_token(issued["token"])
    assert record["package"] == "com.demo"
    assert record["used"] is True
    with pytest.raises(ToolError) as exc:
        gate.consume_token(issued["token"])
    assert exc.value.code == "token_used"


def test_gate_does_not_expose_monotonic():
    """monotonic 值不得出现在对外返回结构中。"""
    gate = approval.ApprovalGate(ttl_seconds=60)
    issued = gate.issue_token("com.demo", "tap", {"x": 1, "y": 2})
    assert "expires_at" not in issued
    assert "expires_at_mono" not in issued
    assert set(issued) == {"token", "expires_in_seconds", "issued_at"}
    record = gate.consume_token(issued["token"])
    assert "expires_at_mono" in record
    assert record["expires_at_mono"] > 0


def test_gate_purge_expired():
    gate = approval.ApprovalGate(ttl_seconds=0.01)
    gate.issue_token("com.demo", "tap", {"x": 1, "y": 2})
    time.sleep(0.05)
    assert gate.purge_expired() == 1


def test_assert_foreground_matches_uses_foreground_module(monkeypatch):
    monkeypatch.setattr(
        "src.core.security.get_foreground_package",
        lambda: {"package": "com.demo", "activity": "com.demo.MainActivity"},
    )
    assert_foreground_matches("com.demo")
    with pytest.raises(ToolError) as exc:
        assert_foreground_matches("com.other")
    assert exc.value.code == "foreground_mismatch"