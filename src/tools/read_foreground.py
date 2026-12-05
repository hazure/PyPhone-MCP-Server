"""前台界面读取工具。

su -c 执行面已授权，仅限非系统应用。三次独立 su 调用：
dumpsys window → uiautomator dump → cat。
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from src.config import UIAUTOMATOR_DUMP_TIMEOUT_SECONDS
from src.core.errors import ToolError
from src.core.foreground import parse_foreground, run_su
from src.registry import mcp

MAX_NODES = 500
DUMP_PATH = "/data/local/tmp/ui.xml"

DUMPSYS_TIMEOUT = 5.0
CAT_TIMEOUT = 5.0


def parse_ui_xml(xml_text: str, max_nodes: int = MAX_NODES) -> tuple[list[dict[str, Any]], bool]:
    """解析 uiautomator dump 的 XML，返回 (节点列表, 是否截断)。"""
    start = xml_text.find("<?xml")
    if start == -1:
        start = xml_text.find("<hierarchy")
    if start == -1:
        raise ToolError("uiautomator dump 输出中未找到 XML", code="xml_not_found")

    try:
        root = ET.fromstring(xml_text[start:])
    except ET.ParseError as exc:
        raise ToolError(f"XML 解析失败: {exc}", code="xml_parse_error") from exc

    nodes: list[dict[str, Any]] = []
    truncated = False
    for elem in root.iter("node"):
        if len(nodes) >= max_nodes:
            truncated = True
            break
        nodes.append(
            {
                "text": elem.get("text", ""),
                "resource_id": elem.get("resource-id", ""),
                "bounds": elem.get("bounds", ""),
                "class": elem.get("class", ""),
            }
        )
    return nodes, truncated


@mcp.tool(
    description=(
        "Read the current foreground app package, activity and UI node tree. "
        "Returns {package, activity, nodes, truncated}. Read-only; uses su -c."
    ),
    annotations={"readOnlyHint": True},
)
def read_foreground() -> dict[str, Any]:
    """读取前台应用包名、活动名与 UI 节点树。"""
    try:
        dumpsys_out = run_su(("dumpsys", "window"), DUMPSYS_TIMEOUT)
        run_su(
            ("uiautomator", "dump", DUMP_PATH),
            UIAUTOMATOR_DUMP_TIMEOUT_SECONDS,
        )
        xml_out = run_su(("cat", DUMP_PATH), CAT_TIMEOUT)

        foreground = parse_foreground(dumpsys_out)
        nodes, truncated = parse_ui_xml(xml_out)
        return {
            "status": "success",
            "package": foreground["package"],
            "activity": foreground["activity"],
            "nodes": nodes,
            "truncated": truncated,
        }
    except ToolError as exc:
        return exc.to_dict()
    except Exception as exc:
        return {"status": "error", "error": "unexpected", "message": str(exc)}