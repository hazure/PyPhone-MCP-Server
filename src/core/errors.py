"""工具层异常类型。

ToolError 表示「预期内的拒绝」：白名单不符、前台不符、token 无效等。
server.py 的 tools/call 会把所有 Exception 包成 isError=True 文本返回，
工具层需要能区分预期拒绝与意外崩溃，故单独定义。
"""

from __future__ import annotations


class ToolError(Exception):
    """预期内的工具拒绝，携带结构化错误码。"""

    def __init__(self, message: str, code: str = "rejected") -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def to_dict(self) -> dict[str, str]:
        return {"status": "error", "error": self.code, "message": self.message}