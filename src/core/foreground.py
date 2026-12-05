"""前台应用探测。

get_foreground_package() 通过 su -c "dumpsys window" 解析当前前台包名。
su -c 执行面已授权，仅限非系统应用。
"""

from __future__ import annotations

import re
import shlex
import subprocess
from typing import Any

from src.core.errors import ToolError

# dumpsys window 中前台窗口的常见字段，按优先级排列
_FOCUS_PATTERNS = (
    re.compile(r"mCurrentFocus=Window\{[^}]*?\s([A-Za-z0-9_.]+)/([A-Za-z0-9_.$]+)\}"),
    re.compile(r"mFocusedApp=ActivityRecord\{[^}]*?\s([A-Za-z0-9_.]+)/([A-Za-z0-9_.$]+)"),
)


def run_su(args: tuple[str, ...], timeout: float) -> str:
    """执行 su -c <args 拼接> 并返回 stdout。

    只接受元组参数，调用方无法注入任意命令字符串；每个参数经 shlex.quote
    包裹后拼接，su -c 收到的是字面量。
    """
    if not isinstance(args, tuple):
        raise TypeError("run_su() requires a tuple of arguments, not a string")
    if not args:
        raise ToolError("空命令", code="su_empty_command")

    command = " ".join(shlex.quote(a) for a in args)
    try:
        result = subprocess.run(
            ["su", "-c", command],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise ToolError(f"su 命令超时: {command}", code="su_timeout") from exc
    except FileNotFoundError as exc:
        raise ToolError("su 可执行文件不存在", code="su_not_found") from exc
    except OSError as exc:
        raise ToolError(f"su 执行失败: {exc}", code="su_os_error") from exc

    if result.returncode != 0:
        raise ToolError(
            f"su 命令返回 {result.returncode}: {(result.stderr or '').strip()}",
            code="su_failed",
        )
    return result.stdout


def parse_foreground(dumpsys_output: str) -> dict[str, str]:
    """从 dumpsys window 输出中解析前台包名与活动名。"""
    for pattern in _FOCUS_PATTERNS:
        match = pattern.search(dumpsys_output)
        if match:
            return {"package": match.group(1), "activity": match.group(2)}
    raise ToolError("无法从 dumpsys window 输出中解析前台应用", code="foreground_unparsed")


def get_foreground_package(timeout: float = 10.0) -> dict[str, Any]:
    """返回 {"package": ..., "activity": ...}。"""
    output = run_su(("dumpsys", "window"), timeout)
    return parse_foreground(output)