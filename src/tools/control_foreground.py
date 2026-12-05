"""前台界面控制工具（两段式审核）。

第一段：不带 token 调用 → 校验白名单 → 签发一次性 token，返回 pending。
第二段：带 token 调用 → 消费 token → 校验前台 → 执行 input tap。

su -c 执行面已授权，仅限非系统应用。系统应用拒绝（b/f 两步）待实现。
"""

from __future__ import annotations

from typing import Any

from src.core import approval
from src.core.errors import ToolError
from src.core.foreground import run_su
from src.core.security import assert_foreground_matches, assert_package_allowed
from src.registry import mcp

SUPPORTED_ACTIONS = ("tap",)
TAP_TIMEOUT = 10.0


@mcp.tool(
    description=(
        "Control the foreground app. First call without token returns "
        "{status:'pending', token, expires_in_seconds, issued_at}; "
        "second call with that token executes. "
        "Only action='tap' is supported. Requires ALLOWED_PACKAGE and su -c."
    ),
    annotations={"readOnlyHint": False},
)
def control_foreground(
    package: str,
    action: str,
    x: int,
    y: int,
    token: str | None = None,
) -> dict[str, Any]:
    """对前台应用执行受控操作，两段式审核。"""
    try:
        # a. 白名单校验
        assert_package_allowed(package)

        # 仅支持 tap
        if action not in SUPPORTED_ACTIONS:
            raise ToolError(
                f"不支持的 action: {action}（当前仅支持 {', '.join(SUPPORTED_ACTIONS)}）",
                code="action_unsupported",
            )

        payload = {"x": int(x), "y": int(y)}

        # c. 无 token → 签发并返回 pending
        if not token:
            issued = approval.issue_token(package, action, payload)
            return {
                "status": "pending",
                "token": issued["token"],
                "expires_in_seconds": issued["expires_in_seconds"],
                "issued_at": issued["issued_at"],
                "package": package,
                "action": action,
                "payload": payload,
            }

        # d. 有 token → 消费并校验一致性
        record = approval.consume_token(token)
        if record["package"] != package:
            raise ToolError("token 与 package 不匹配", code="token_package_mismatch")
        if record["action"] != action:
            raise ToolError("token 与 action 不匹配", code="token_action_mismatch")
        if record["payload"] != payload:
            raise ToolError("token 与 payload 不匹配", code="token_payload_mismatch")

        # e. 前台校验
        assert_foreground_matches(package)

        # g. 执行点击
        run_su(("input", "tap", str(payload["x"]), str(payload["y"])), TAP_TIMEOUT)

        return {
            "status": "executed",
            "package": package,
            "action": action,
            "payload": payload,
        }
    except ToolError as exc:
        return exc.to_dict()
    except Exception as exc:
        return {"status": "error", "error": "unexpected", "message": str(exc)}