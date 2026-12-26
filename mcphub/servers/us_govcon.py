"""美国政府合同 MCP：USAspending（免 Key）+ FPDS ATOM（免 Key）+ SAM.gov Opportunities（需免费 Key）。"""

from __future__ import annotations

import os
import re
from datetime import date, timedelta

from ..envelope import fail, ok
from ..http import fetch, get_json
from ..server import make_server, run

USASPENDING = "https://api.usaspending.gov/api/v2"
FPDS_ATOM = "https://www.fpds.gov/ezsearch/FEEDS/ATOM"

CONTRACT_TYPES = ["A", "B", "C", "D"]
GRANT_TYPES = ["02", "03", "04", "05"]

AWARD_FIELDS = [
    "Award ID",
    "Recipient Name",
    "Award Amount",
    "Start Date",
    "End Date",
    "Awarding Agency",
    "Awarding Sub Agency",
    "Description",
    "Contract Award Type",
]


def _default_dates(start_date: str | None, end_date: str | None) -> tuple[str, str]:
    end = end_date or date.today().isoformat()
    today = date.today()
    if not start_date:
        start = (today - timedelta(days=365)).isoformat()
    else:
        start = start_date
    return start, end


def _filters(keyword: str | None, agency: str | None, naics: str | None,
             start: str, end: str, award_types: str) -> dict:
    f: dict = {
        "award_type_codes": GRANT_TYPES if award_types == "grants" else CONTRACT_TYPES,
        "time_period": [{"start_date": start, "end_date": end}],
    }
    if keyword:
        f["keywords"] = [keyword]
    if agency:
        f["agencies"] = [{"type": "awarding", "tier": "toptier", "name": agency}]
    if naics:
        f["naics_codes"] = [naics]
    return f


def search_awards(keyword: str | None = None, agency: str | None = None, naics: str | None = None,
                  start_date: str | None = None, end_date: str | None = None,
                  award_types: str = "contracts", limit: int = 10) -> dict:
    """检索美国联邦合同/拨款（USAspending，免 Key）。

    Args:
        keyword: 关键词，如 "laptop"、"cybersecurity"
        agency: 授标机构全称，如 "Department of Defense"
        naics: NAICS 行业码，如 "334111"
        start_date / end_date: YYYY-MM-DD，默认最近 12 个月
        award_types: contracts（合同）| grants（拨款）
        limit: 返回条数（≤50）
    """
    start, end = _default_dates(start_date, end_date)
    limit = max(1, min(int(limit), 50))
    body = {
        "filters": _filters(keyword, agency, naics, start, end, award_types),
        "fields": AWARD_FIELDS,
        "page": 1,
        "limit": limit,
        "sort": "Award Amount",
        "order": "desc",
    }
    try:
        data = get_json(
            f"{USASPENDING}/search/spending_by_award/",
            method="POST",
            json_body=body,
            headers={"Content-Type": "application/json"},
            cache_ttl=3600,
        )
    except Exception as exc:
        return fail(f"USAspending 请求失败：{exc}", source="api.usaspending.gov")
    return ok(
        {
            "filters": {"keyword": keyword, "agency": agency, "naics": naics, "start_date": start,
                        "end_date": end, "award_types": award_types},
            "returned": len(data.get("results", [])),
            "has_next": (data.get("page_metadata") or {}).get("hasNext", False),
            "items": data.get("results", []),
        },
        source="USAspending.gov（api.usaspending.gov）",
    )


def award_count(keyword: str | None = None, agency: str | None = None, naics: str | None = None,
                start_date: str | None = None, end_date: str | None = None,
                award_types: str = "contracts") -> dict:
    """按关键词统计美国联邦授标数量与金额（按授标类型分类计数）。"""
    start, end = _default_dates(start_date, end_date)
    body = {"filters": _filters(keyword, agency, naics, start, end, award_types)}
    try:
        data = get_json(
            f"{USASPENDING}/search/spending_by_award_count/",
            method="POST",
            json_body=body,
            headers={"Content-Type": "application/json"},
            cache_ttl=3600,
        )
    except Exception as exc:
        return fail(f"USAspending 请求失败：{exc}", source="api.usaspending.gov")
    return ok(
        {"filters": {"keyword": keyword, "agency": agency, "start_date": start, "end_date": end},
         "counts": data.get("results", {})},
        source="USAspending.gov",
    )


def top_recipients(keyword: str | None = None, agency: str | None = None,
                   start_date: str | None = None, end_date: str | None = None,
                   limit: int = 10) -> dict:
    """某关键词/机构下拿钱最多的承包商（USAspending spending_by_category/recipient）。"""
    start, end = _default_dates(start_date, end_date)
    limit = max(1, min(int(limit), 30))
    body = {
        "filters": _filters(keyword, agency, None, start, end, "contracts"),
        "category": "recipient",
        "limit": limit,
        "page": 1,
    }
    try:
        data = get_json(
            f"{USASPENDING}/search/spending_by_category/recipient/",
            method="POST",
            json_body=body,
            headers={"Content-Type": "application/json"},
            cache_ttl=3600,
        )
    except Exception as exc:
        return fail(f"USAspending 请求失败：{exc}", source="api.usaspending.gov")
    return ok(
        {"filters": {"keyword": keyword, "agency": agency, "start_date": start, "end_date": end},
         "items": data.get("results", [])},
        source="USAspending.gov",
    )


def agency_spending() -> dict:
    """联邦各机构当财年预算/拨付/支出总览（USAspending toptier agencies）。"""
    try:
        data = get_json(f"{USASPENDING}/references/toptier_agencies/", cache_ttl=86400)
    except Exception as exc:
        return fail(f"USAspending 请求失败：{exc}", source="api.usaspending.gov")
    rows = data.get("results", [])
    rows.sort(key=lambda r: -(r.get("budget_authority_amount") or 0))
    return ok(
        {"count": len(rows), "items": rows[:30]},
        source="USAspending.gov",
    )


def search_opportunities(keyword: str, limit: int = 10, posted_days: int = 60) -> dict:
    """检索 SAM.gov 采购机会（需要免费申请 SAM_API_KEY，无 Key 时返回提示）。"""
    api_key = os.environ.get("SAM_API_KEY", "")
    if not api_key:
        return fail(
            "未配置 SAM_API_KEY",
            source="sam.gov",
            hint="到 https://open.gsa.gov/api/ 申请免费 API Key 后设置环境变量 SAM_API_KEY；"
                 "没有 Key 时可先用 search_awards / top_recipients 了解历史合同。",
        )
    today = date.today()
    posted_from = (today - timedelta(days=posted_days)).strftime("%m/%d/%Y")
    posted_to = today.strftime("%m/%d/%Y")
    try:
        data = get_json(
            f"https://api.sam.gov/opportunities/v2/search",
            params={
                "api_key": api_key,
                "keyword": keyword,
                "limit": max(1, min(int(limit), 50)),
                "postedFrom": posted_from,
                "postedTo": posted_to,
            },
            cache_ttl=1800,
        )
    except Exception as exc:
        return fail(f"SAM.gov 请求失败：{exc}", source="sam.gov")
    return ok(
        {"keyword": keyword, "returned": len(data.get("opportunitiesData", [])),
         "items": data.get("opportunitiesData", [])},
        source="SAM.gov Opportunities API",
    )


_ENTRY_RE = re.compile(r"<entry>(.*?)</entry>", re.S)


def _tag(xml: str, tag: str) -> str:
    m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", xml, re.S)
    if not m:
        return ""
    return re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1)).strip()


def fpds_search(keyword: str, limit: int = 10) -> dict:
    """检索 FPDS 联邦采购合同数据（ATOM feed，免 Key）。"""
    limit = max(1, min(int(limit), 30))
    try:
        r = fetch(
            FPDS_ATOM,
            params={"FEEDNAME": "PUBLIC", "q": keyword, "start": 0},
            cache_ttl=3600,
        )
    except Exception as exc:
        return fail(f"FPDS 请求失败：{exc}", source="fpds.gov")
    if r.status != 200:
        return fail(f"FPDS HTTP {r.status}", source="fpds.gov")
    items = []
    for m in _ENTRY_RE.finditer(r.text):
        e = m.group(1)
        link = re.search(r'<link[^>]*href="([^"]+)"', e)
        agency = re.search(r'<ns1:agencyID[^>]*name="([^"]*)"', e)
        items.append(
            {
                "title": _tag(e, "title"),
                "url": (link.group(1).replace("&amp;", "&") if link else ""),
                "modified": _tag(e, "modified"),
                "piid": _tag(e, "ns1:PIID"),
                "agency": agency.group(1) if agency else "",
                "obligated_amount": _tag(e, "ns1:obligatedAmount"),
                "description": _tag(e, "ns1:descriptionOfContractRequirement")[:200],
            }
        )
        if len(items) >= limit:
            break
    return ok({"keyword": keyword, "returned": len(items), "items": items}, source="FPDS-NG ATOM feed")


TOOLS = {
    "search_awards": search_awards,
    "award_count": award_count,
    "top_recipients": top_recipients,
    "agency_spending": agency_spending,
    "search_opportunities": search_opportunities,
    "fpds_search": fpds_search,
}


def build():
    mcp = make_server(
        "us-govcon",
        "美国政府合同 MCP：USAspending 合同检索/计数/头部承包商/机构支出，FPDS 合同检索，SAM.gov 采购机会（需 Key）。",
        8014,
    )
    for name, fn in TOOLS.items():
        mcp.add_tool(fn, name=name)
    return mcp


if __name__ == "__main__":
    run(build(), 8014)
