"""全局配置与运行环境定义。"""

from __future__ import annotations

import os

# 服务监听配置
HOST: str = os.environ.get("HOST", "0.0.0.0")
PORT: int = int(os.environ.get("PORT", 3000))

# 可选访问令牌：设置后 MCP 端点要求 Authorization: Bearer <token>
AUTH_TOKEN: str = os.environ.get("MCP_AUTH_TOKEN", "").strip()

# Termux 运行环境
TERMUX_PREFIX: str = "/data/data/com.termux/files/usr"
TERMUX_HOME: str = "/data/data/com.termux/files/home"

# 前台控制白名单：默认 org.lichess.mobileV2，可用环境变量覆盖；置空表示全部拒绝
ALLOWED_PACKAGE: str = os.environ.get("ALLOWED_PACKAGE", "org.lichess.mobileV2").strip()

# 控制令牌有效期（秒），单次有效
CONTROL_TOKEN_TTL_SECONDS: float = float(os.environ.get("CONTROL_TOKEN_TTL_SECONDS", "120"))

# uiautomator dump 与 dumpsys 合并命令的整体超时（秒）
UIAUTOMATOR_DUMP_TIMEOUT_SECONDS: float = float(
    os.environ.get("UIAUTOMATOR_DUMP_TIMEOUT_SECONDS", "10")
)

# 截图文件存放目录（root 可写，不在用户沙箱内）
SCREENSHOT_DIR: str = os.environ.get("SCREENSHOT_DIR", "/data/local/tmp")

# screencap 执行超时（秒）
SCREENSHOT_TIMEOUT_SECONDS: float = float(os.environ.get("SCREENSHOT_TIMEOUT_SECONDS", "10"))

# am start 执行超时（秒）
APP_LAUNCH_TIMEOUT_SECONDS: float = float(os.environ.get("APP_LAUNCH_TIMEOUT_SECONDS", "10"))
