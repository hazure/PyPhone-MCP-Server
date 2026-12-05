"""审核闸门：单次有效、TTL 到期的控制令牌。

纯内存字典 + threading.Lock。服务重启即失效，符合「单次有效」语义，
不引入状态文件与清理逻辑。ThreadingHTTPServer 多线程并发，锁是必须的。
"""

from __future__ import annotations

import secrets
import threading
import time
from typing import Any

from src.config import CONTROL_TOKEN_TTL_SECONDS
from src.core.errors import ToolError


class ApprovalGate:
    """内存态令牌闸门。"""

    def __init__(self, ttl_seconds: float | None = None) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, dict[str, Any]] = {}
        self._ttl = CONTROL_TOKEN_TTL_SECONDS if ttl_seconds is None else ttl_seconds

    @property
    def ttl(self) -> float:
        return self._ttl

    def issue_token(self, package: str, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        """签发一次性令牌，返回 token 与相对有效期。

        过期判断用 time.monotonic()，不受墙钟跳变影响；monotonic 值不对外暴露，
        调用方拿到的是 expires_in_seconds 相对秒数与墙钟 issued_at 展示值。
        """
        token = secrets.token_urlsafe(32)
        issued_at_wall = time.time()
        expires_at_mono = time.monotonic() + self._ttl
        with self._lock:
            self._records[token] = {
                "package": package,
                "action": action,
                "payload": dict(payload),
                "expires_at_mono": expires_at_mono,
                "issued_at_wall": issued_at_wall,
                "used": False,
            }
        return {
            "token": token,
            "expires_in_seconds": self._ttl,
            "issued_at": issued_at_wall,
        }

    def consume_token(self, token: str) -> dict[str, Any]:
        """消费令牌：不存在 / 过期 / 已用 均抛 ToolError；命中则标记 used=True。"""
        with self._lock:
            record = self._records.get(token)
            if record is None:
                raise ToolError("token 不存在", code="token_unknown")
            if record["used"]:
                raise ToolError("token 已被使用", code="token_used")
            if time.monotonic() >= record["expires_at_mono"]:
                raise ToolError("token 已过期", code="token_expired")
            record["used"] = True
            return dict(record)

    def purge_expired(self) -> int:
        """清理过期记录，返回清理条数。"""
        now = time.monotonic()
        with self._lock:
            stale = [k for k, v in self._records.items() if now >= v["expires_at_mono"]]
            for key in stale:
                del self._records[key]
        return len(stale)

    def reset(self) -> None:
        """清空全部记录（测试用）。"""
        with self._lock:
            self._records.clear()


gate = ApprovalGate()


def issue_token(package: str, action: str, payload: dict[str, Any]) -> dict[str, Any]:
    return gate.issue_token(package, action, payload)


def consume_token(token: str) -> dict[str, Any]:
    return gate.consume_token(token)