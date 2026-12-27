"""生成 MCPHub 最近 7 个完整自然日的访问量与工具使用量报告。"""

from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVERS = [
    "cn-bidding",
    "cn-tariff",
    "trade-compliance",
    "us-govcon",
    "global-clinical",
    "global-patent",
]
LABELS = {
    "cn-bidding": "中国招投标商机",
    "cn-tariff": "中国 HS/关税",
    "trade-compliance": "全球贸易合规",
    "us-govcon": "美国政府合同",
    "global-clinical": "全球临床与药品审批",
    "global-patent": "全球专利 FTO",
    "aggregate": "聚合入口控制请求",
}


def wrangler_command() -> list[str]:
    local = ROOT / "workers" / "node_modules" / ".bin" / "wrangler.cmd"
    if local.exists():
        return [str(local)]
    if sys.platform == "win32":
        return ["wrangler.cmd"]
    return ["wrangler"]


def query_usage(start: str, end: str) -> list[dict]:
    sql = (
        "SELECT day,server,kind,name,count FROM usage_daily "
        f"WHERE day >= '{start}' AND day <= '{end}' "
        "ORDER BY day,server,kind,name"
    )
    command = wrangler_command() + [
        "d1",
        "execute",
        "mcphub-data",
        "--remote",
        "--json",
        "--command",
        sql,
    ]
    completed = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"Cloudflare D1 查询失败：{detail[-1000:]}")
    stdout = completed.stdout
    start_index = stdout.find("[")
    if start_index < 0:
        raise RuntimeError(f"无法解析 Wrangler 输出：{stdout[-500:]}")
    payload, _ = json.JSONDecoder().raw_decode(stdout[start_index:])
    if not payload:
        return []
    return payload[0].get("results", [])


def render(rows: list[dict], start: str, end: str) -> str:
    by_server: dict[str, dict[str, int]] = defaultdict(lambda: {"request": 0, "tool_call": 0})
    tools: dict[str, Counter[str]] = defaultdict(Counter)
    daily: dict[str, dict[str, int]] = defaultdict(lambda: {"request": 0, "tool_call": 0})

    for row in rows:
        server = str(row["server"])
        kind = str(row["kind"])
        count = int(row["count"])
        if kind not in {"request", "tool_call"}:
            continue
        by_server[server][kind] += count
        daily[str(row["day"])][kind] += count
        if kind == "tool_call":
            tools[server][str(row["name"])] += count

    total_requests = sum(item["request"] for item in by_server.values())
    total_calls = sum(item["tool_call"] for item in by_server.values())
    active_days = len(daily)
    used_servers = sum(1 for name in SERVERS if by_server[name]["tool_call"] > 0)

    lines = [
        "# MCPHub 每周用量报告",
        "",
        f"统计周期：{start} 至 {end}（UTC，最近 7 天，含今天）",
        "",
        "## 总览",
        "",
        f"- MCP 请求总数：{total_requests}",
        f"- 工具调用总数：{total_calls}",
        f"- 有请求的活跃天数：{active_days}/7",
        f"- 产生工具调用的行业 MCP：{used_servers}/6",
        "",
        "## 6 个行业 MCP",
        "",
        "| 行业 MCP | MCP 请求 | 工具调用 | 调用过的工具数 | Top 工具 |",
        "|---|---:|---:|---:|---|",
    ]
    for name in SERVERS:
        stats = by_server[name]
        top = "、".join(f"`{tool}` {count}" for tool, count in tools[name].most_common(3)) or "—"
        lines.append(
            f"| `{name}` {LABELS[name]} | {stats['request']} | {stats['tool_call']} | "
            f"{len(tools[name])} | {top} |"
        )

    aggregate = by_server["aggregate"]
    if aggregate["request"] or aggregate["tool_call"]:
        lines.extend(
            [
                "",
                f"聚合入口 `/mcp` 的 initialize / tools/list 等控制请求：{aggregate['request']}。"
                "聚合入口上的工具调用已计入对应行业 MCP。",
            ]
        )

    lines.extend(["", "## 每日趋势", "", "| 日期 (UTC) | MCP 请求 | 工具调用 |", "|---|---:|---:|"])
    day = date.fromisoformat(start)
    last = date.fromisoformat(end)
    while day <= last:
        key = day.isoformat()
        lines.append(f"| {key} | {daily[key]['request']} | {daily[key]['tool_call']} |")
        day += timedelta(days=1)

    if total_calls == 0:
        lines.extend(["", "> 本周期没有工具调用。若这是首次启用统计，属正常现象。"])
    return "\n".join(lines)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    today = datetime.now(timezone.utc).date()
    end = today
    start = end - timedelta(days=6)
    try:
        rows = query_usage(start.isoformat(), end.isoformat())
    except Exception as exc:  # noqa: BLE001
        print(f"生成用量报告失败：{exc}", file=sys.stderr)
        return 1
    print(render(rows, start.isoformat(), end.isoformat()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
