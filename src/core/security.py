import os
from src.config import TERMUX_HOME, ALLOWED_PACKAGE
from src.core.errors import ToolError
from src.core.foreground import get_foreground_package

def resolve_safe_path(requested_path: str) -> str:
    """
    Resolve a path and ensure it stays within the TERMUX_HOME sandbox.
    Handles absolute paths and relative paths (including ../ escapes).
    """
    if os.path.isabs(requested_path):
        abs_path = os.path.normpath(requested_path)
    else:
        abs_path = os.path.normpath(os.path.join(TERMUX_HOME, requested_path))
        
    real_home = os.path.realpath(TERMUX_HOME)
    real_path = os.path.realpath(abs_path)
    try:
        inside = os.path.commonpath([real_home, real_path]) == real_home
    except ValueError:
        inside = False
    if not inside:
        raise ValueError(
            f"Security Error: Path '{requested_path}' escapes the sandbox. "
            f"All operations are restricted to {TERMUX_HOME}."
        )
    return abs_path


def assert_package_allowed(package: str) -> None:
    """校验包名是否命中白名单；ALLOWED_PACKAGE 为空时一律拒绝。"""
    if not ALLOWED_PACKAGE:
        raise ToolError("ALLOWED_PACKAGE 未配置", code="package_not_configured")
    if package != ALLOWED_PACKAGE:
        raise ToolError("包名不在白名单", code="package_not_allowed")


def assert_foreground_matches(package: str) -> None:
    """校验当前前台包名与目标包名一致。

    依赖 get_foreground_package()，后者通过 su -c "dumpsys window" 取前台包名。
    """
    current = get_foreground_package()
    if current.get("package") != package:
        raise ToolError(
            f"前台包名与白名单不一致: 当前 {current.get('package')}",
            code="foreground_mismatch",
        )