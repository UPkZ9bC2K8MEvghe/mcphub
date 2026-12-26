"""全球专利 FTO MCP。

Provider 链（按配置自动选择）：
1. USPTO Open Data Portal（USPTO_API_KEY，免费申请）
2. European Patent Office OPS（EPO_OPS_KEY / EPO_OPS_SECRET，免费 4GB/月）
3. PatentsView（PATENTSVIEW_API_KEY，免费申请）
4. 本地 FTS 索引（随包 patent_seed.json，含示例数据，开箱可用）

说明：本机网络对 patents.google.com / patentscope / espacenet 均不可达，
因此不内置抓取；配置任一免费 Key 即可切换到真实数据。
"""

from __future__ import annotations

import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

import httpx

from ..config import (
    DATA_DIR,
    EPO_OPS_KEY,
    EPO_OPS_SECRET,
    PATENTSVIEW_API_KEY,
    USPTO_API_KEY,
)
from ..envelope import fail, ok
from ..http import fetch, get_json
from ..server import make_server, run

SEED = DATA_DIR / "patent_seed.json"
USPTO_ODP = "https://api.uspto.gov/api/v1/patent/applications/search"
PATENTSVIEW = "https://search.patentsview.org/api/v1/patent/"
EPO_TOKEN = "https://ops.epo.org/3.2/auth/accesstoken"
EPO_SEARCH = "https://ops.epo.org/3.2/rest-services/published-data/search"

_TOKEN_RE = re.compile(r"[A-Za-z0-9\u4e00-\u9fff]+")


def providers_status() -> dict:
    """查看当前可用的专利数据 provider。"""
    return ok(
        {
            "uspto_odp": {"configured": bool(USPTO_API_KEY), "env": "USPTO_API_KEY"},
            "epo_ops": {"configured": bool(EPO_OPS_KEY and EPO_OPS_SECRET), "env": "EPO_OPS_KEY/EPO_OPS_SECRET"},
            "patentsview": {"configured": bool(PATENTSVIEW_API_KEY), "env": "PATENTSVIEW_API_KEY"},
            "local_index": {"configured": SEED.exists(), "path": str(SEED), "records": len(_seed())},
            "active": _active_provider(),
        },
        source="mcphub configuration",
        warnings=["无任何 Key 时使用本地示例索引（标记 sample=true），仅用于验证工具链，不代表真实法律状态。"],
    )


def _active_provider() -> str:
    if USPTO_API_KEY:
        return "uspto_odp"
    if EPO_OPS_KEY and EPO_OPS_SECRET:
        return "epo_ops"
    if PATENTSVIEW_API_KEY:
        return "patentsview"
    return "local"


@lru_cache(maxsize=1)
def _seed() -> list[dict]:
    if not SEED.exists():
        return []
    return json.loads(Path(SEED).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _fts() -> sqlite3.Connection | None:
    rows = _seed()
    if not rows:
        return None
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS patents USING fts5(pid, title, abstract, assignee, cpc)")
    for r in rows:
        conn.execute(
            "INSERT INTO patents (pid, title, abstract, assignee, cpc) VALUES (?,?,?,?,?)",
            (r["patent_id"], r["title"], r.get("abstract", ""), r.get("assignee", ""), " ".join(r.get("cpc", []))),
        )
    return conn


def _norm_tokens(s: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(s or "") if len(t) > 1]


def _local_search(query: str | None, assignee: str | None, date_from: str | None,
                  date_to: str | None, limit: int) -> list[dict]:
    rows = _seed()
    if not rows:
        return []
    q_tokens = _norm_tokens(query or "")
    a_tokens = _norm_tokens(assignee or "")
    scored = []
    for r in rows:
        blob = " ".join([r.get("title", ""), r.get("abstract", ""), r.get("assignee", ""), " ".join(r.get("cpc", []))]).lower()
        score = sum(1 for t in q_tokens if t in blob)
        if q_tokens and score == 0:
            continue
        if a_tokens and not any(t in (r.get("assignee", "") + " " + " ".join(r.get("assignees", []))).lower() for t in a_tokens):
            continue
        d = r.get("filing_date") or r.get("grant_date") or ""
        if date_from and d and d < date_from:
            continue
        if date_to and d and d > date_to:
            continue
        scored.append((score, r))
    scored.sort(key=lambda x: (-x[0], x[1].get("filing_date") or ""))
    return [r for _, r in scored[:limit]]


def _uspto_search(query: str, limit: int) -> list[dict]:
    r = fetch(
        USPTO_ODP,
        params={"q": query, "limit": limit, "offset": 0},
        headers={"X-API-KEY": USPTO_API_KEY, "Accept": "application/json"},
        cache_ttl=3600,
    )
    if r.status != 200:
        raise RuntimeError(f"USPTO ODP HTTP {r.status}")
    data = json.loads(r.text)
    raw = data.get("patentApplications") or data.get("results") or data.get("data") or []
    items = []
    for p in raw[:limit]:
        items.append(
            {
                "patent_id": p.get("patentNumber") or p.get("applicationNumber") or p.get("id"),
                "title": p.get("inventionTitle") or p.get("title"),
                "assignee": p.get("applicantName") or (p.get("assignee") or {}).get("name") if isinstance(p.get("assignee"), dict) else p.get("applicantName"),
                "filing_date": p.get("filingDate"),
                "grant_date": p.get("grantDate"),
                "provider": "uspto_odp",
                "raw": p,
            }
        )
    return items


def _patentsview_search(query: str, assignee: str | None, date_from: str | None,
                        date_to: str | None, limit: int) -> list[dict]:
    q: dict = {"_text_any": {"patent_title": query}} if query else {}
    if assignee:
        q = {"_and": [q, {"_text_any": {"assignee_organization": assignee}}]} if q else {
            "_text_any": {"assignee_organization": assignee}
        }
    if date_from or date_to:
        cond = {}
        if date_from:
            cond["_gte"] = {"patent_date": date_from}
        if date_to:
            cond["_lte"] = {"patent_date": date_to}
        q = {"_and": [q, cond]} if q else cond
    params = {
        "q": json.dumps(q) if q else json.dumps({"_gte": {"patent_date": "2000-01-01"}}),
        "f": json.dumps(["patent_id", "patent_title", "patent_date", "patent_abstract", "assignees"]),
        "o": json.dumps({"per_page": limit}),
    }
    r = fetch(
        PATENTSVIEW,
        params=params,
        headers={"X-Api-Key": PATENTSVIEW_API_KEY, "Accept": "application/json"},
        cache_ttl=3600,
    )
    if r.status != 200:
        raise RuntimeError(f"PatentsView HTTP {r.status}")
    data = json.loads(r.text)
    items = []
    for p in (data.get("patents") or [])[:limit]:
        assignees = [a.get("assignee_organization") for a in (p.get("assignees") or []) if a.get("assignee_organization")]
        items.append(
            {
                "patent_id": p.get("patent_id"),
                "title": p.get("patent_title"),
                "abstract": (p.get("patent_abstract") or "")[:600],
                "assignee": "; ".join(assignees),
                "assignees": assignees,
                "filing_date": p.get("patent_date"),
                "grant_date": p.get("patent_date"),
                "provider": "patentsview",
            }
        )
    return items


def _epo_token() -> str:
    r = httpx.post(
        EPO_TOKEN,
        data={"grant_type": "client_credentials"},
        auth=(EPO_OPS_KEY, EPO_OPS_SECRET),
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


_epo_cache: dict = {}


def _epo_search(query: str, limit: int) -> list[dict]:
    if "token" not in _epo_cache:
        _epo_cache["token"] = _epo_token()
    r = httpx.get(
        EPO_SEARCH,
        params={"q": f"ti={query}", "Range": f"1-{min(limit, 100)}"},
        headers={"Authorization": f"Bearer {_epo_cache['token']}", "Accept": "application/json"},
        timeout=40,
    )
    if r.status_code != 200:
        raise RuntimeError(f"EPO OPS HTTP {r.status_code}")
    data = r.json()
    docs = data.get("ops:world-patent-data", {}).get("ops:biblio-search", {}).get("ops:search-result", {}).get(
        "exchange-documents", []
    )
    if isinstance(docs, dict):
        docs = [docs]
    items = []
    for d in docs[:limit]:
        doc = d.get("exchange-document", {})
        if isinstance(doc, list):
            doc = doc[0]
        number = f"{doc.get('@country', '')}{doc.get('@doc-number', '')}{doc.get('@kind', '')}"
        title = ""
        for t in (doc.get("bibliographic-data", {}).get("invention-title") or []):
            if isinstance(t, dict):
                title = t.get("$") or t.get("")
                if title:
                    break
        items.append(
            {
                "patent_id": number,
                "title": title,
                "assignee": "",
                "filing_date": "",
                "grant_date": "",
                "provider": "epo_ops",
            }
        )
    return items


def _search(query: str | None, assignee: str | None, date_from: str | None,
            date_to: str | None, limit: int, provider: str) -> tuple[list[dict], str]:
    p = _active_provider() if provider == "auto" else provider
    try:
        if p == "uspto_odp" and USPTO_API_KEY:
            return _uspto_search(" ".join(filter(None, [query, assignee])), limit), p
        if p == "patentsview" and PATENTSVIEW_API_KEY:
            return _patentsview_search(query or "", assignee, date_from, date_to, limit), p
        if p == "epo_ops" and EPO_OPS_KEY and EPO_OPS_SECRET:
            return _epo_search(" ".join(filter(None, [query, assignee])) or "patent", limit), p
    except Exception:
        if provider != "auto":
            raise
    return _local_search(query, assignee, date_from, date_to, limit), "local"


def patent_search(query: str | None = None, assignee: str | None = None,
                  date_from: str | None = None, date_to: str | None = None,
                  limit: int = 10, provider: str = "auto") -> dict:
    """专利检索（关键词 / 申请人 / 日期）。

    Args:
        query: 关键词，如 "solid state battery"
        assignee: 申请人/权利人，如 "Toyota"
        date_from / date_to: YYYY-MM-DD
        limit: 条数
        provider: auto | uspto_odp | epo_ops | patentsview | local
    """
    if not (query or assignee):
        return fail("query 或 assignee 至少提供一个")
    limit = max(1, min(int(limit), 50))
    try:
        items, used = _search(query, assignee, date_from, date_to, limit, provider)
    except Exception as exc:
        return fail(f"专利检索失败：{exc}", source=provider,
                    hint="检查对应 API Key；或改用 provider='local' 验证工具链。")
    warnings = []
    if used == "local":
        warnings.append("当前使用本地示例索引（sample=true），仅用于验证工具链；配置 USPTO_API_KEY / EPO_OPS / PATENTSVIEW_API_KEY 后返回真实数据。")
    return ok(
        {"query": query, "assignee": assignee, "date_from": date_from, "date_to": date_to,
         "provider": used, "returned": len(items), "items": items},
        source=f"patent provider: {used}",
        warnings=warnings or None,
    )


def patent_detail(patent_id: str, provider: str = "auto") -> dict:
    """按专利号取详情（本地索引精确匹配，或透传 provider 搜索结果）。"""
    pid = (patent_id or "").strip()
    if not pid:
        return fail("patent_id 不能为空", hint="例如 US10123456B2 或 SAMPLE-0001")
    for r in _seed():
        if r["patent_id"].lower() == pid.lower():
            return ok(r, source="local index (sample data)")
    try:
        items, used = _search(pid, None, None, None, 5, provider)
    except Exception as exc:
        return fail(f"查询失败：{exc}", source=provider)
    exact = [i for i in items if (i.get("patent_id") or "").lower() == pid.lower()] or items[:1]
    if not exact:
        return fail(f"未找到 {pid}", source=used)
    return ok(exact[0], source=f"patent provider: {used}")


def family_lookup(patent_id: str) -> dict:
    """同族专利查询（需要 EPO OPS Key；无 Key 时提示）。"""
    if not (EPO_OPS_KEY and EPO_OPS_SECRET):
        return fail("同族查询需要 EPO OPS Key", source="epo_ops",
                    hint="在 https://developers.epo.org 注册免费应用，设置 EPO_OPS_KEY / EPO_OPS_SECRET")
    try:
        token = _epo_token()
        r = httpx.get(
            f"https://ops.epo.org/3.2/rest-services/published-data/publication/docdb/{patent_id}/family",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            timeout=40,
        )
        if r.status_code != 200:
            return fail(f"EPO OPS HTTP {r.status_code}", source="epo_ops")
        return ok(r.json(), source="EPO OPS family service")
    except Exception as exc:
        return fail(f"EPO OPS 请求失败：{exc}", source="epo_ops")


def assignee_landscape(query: str | None = None, assignee: str | None = None,
                       date_from: str | None = None, date_to: str | None = None,
                       limit: int = 20) -> dict:
    """申请人/技术布局聚合：返回申请人、年份、CPC 分布。"""
    items, used = _search(query, assignee, date_from, date_to, max(50, limit), "auto")
    by_assignee: dict[str, int] = {}
    by_year: dict[str, int] = {}
    by_cpc: dict[str, int] = {}
    for it in items:
        a = (it.get("assignee") or "未标注").split(";")[0].strip()
        by_assignee[a] = by_assignee.get(a, 0) + 1
        y = (it.get("filing_date") or it.get("grant_date") or "")[:4]
        if y:
            by_year[y] = by_year.get(y, 0) + 1
        for c in (it.get("cpc") or []):
            by_cpc[c] = by_cpc.get(c, 0) + 1

    def top(d: dict, n=10):
        return [{"key": k, "count": v} for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:n]]

    return ok(
        {"query": query, "assignee": assignee, "provider": used, "scanned": len(items),
         "top_assignees": top(by_assignee), "by_year": sorted(({"key": k, "count": v} for k, v in by_year.items()),
                                                             key=lambda x: x["key"]),
         "top_cpc": top(by_cpc)},
        source=f"patent provider: {used}",
        warnings=["基于当前结果集聚合，非全库统计。"] if used != "local" else ["本地示例数据，仅演示聚合逻辑。"],
    )


def fto_screen(product_keywords: str, assignee: str | None = None, limit: int = 20) -> dict:
    """FTO 初筛（启发式）：按产品关键词找相关专利并给出关注等级，不构成法律意见。"""
    keywords = (product_keywords or "").strip()
    if not keywords:
        return fail("product_keywords 不能为空", hint="例如 'wireless charging coil'")
    items, used = _search(keywords, assignee, None, None, limit, "auto")
    kws = set(_norm_tokens(keywords))
    screened = []
    for it in items:
        blob = (it.get("title", "") + " " + it.get("abstract", "")).lower()
        overlap = len([k for k in kws if k in blob])
        level = "高" if overlap >= max(2, len(kws)) else ("中" if overlap >= 2 else "低")
        screened.append(
            {
                "patent_id": it.get("patent_id"),
                "title": it.get("title"),
                "assignee": it.get("assignee"),
                "date": it.get("filing_date") or it.get("grant_date"),
                "keyword_overlap": overlap,
                "attention": level,
                "provider": used,
            }
        )
    screened.sort(key=lambda x: (-x["keyword_overlap"], x["patent_id"] or ""))
    return ok(
        {"keywords": keywords, "provider": used, "candidates": screened[:limit]},
        source=f"patent provider: {used}",
        warnings=[
            "FTO 初筛为关键词启发式，不能替代权利要求比对与律师意见；请对高关注专利逐篇阅读权利要求。"
        ],
    )


TOOLS = {
    "providers_status": providers_status,
    "patent_search": patent_search,
    "patent_detail": patent_detail,
    "family_lookup": family_lookup,
    "assignee_landscape": assignee_landscape,
    "fto_screen": fto_screen,
}


def build():
    mcp = make_server(
        "global-patent",
        "全球专利 FTO：专利检索/详情/同族/申请人布局/FTO 初筛；支持 USPTO ODP、EPO OPS、PatentsView 与本地示例索引。",
        8016,
    )
    for name, fn in TOOLS.items():
        mcp.add_tool(fn, name=name)
    return mcp


if __name__ == "__main__":
    run(build(), 8016)
