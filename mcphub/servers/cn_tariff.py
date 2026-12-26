"""中国 HS 归类 / 关税 / 进出口 MCP。

- 税则明细：365area 公开页面（第三方整理，字段与海关/税则委公告一致，但以官方为准），
  带 7 天磁盘缓存；离线时回退到随包种子数据 mcphub/data/cn_hs_seed.json。
- 进出口：UN Comtrade 公共预览 API（免 Key，年度 HS 6 位）。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..config import DATA_DIR
from ..envelope import fail, ok
from ..http import fetch
from ..server import make_server, run
from . import _comtrade

BASE = "https://www.365area.com"
DETAIL_URL = BASE + "/hscode/detail/{code}"
SEARCH_URL = BASE + "/hscode/"
SEED = DATA_DIR / "cn_hs_seed.json"

_ROW_RE = re.compile(r"<tr>\s*<td[^>]*>\s*([^<]+?)\s*</td>\s*<td[^>]*>(.*?)</td>\s*</tr>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")

def _clean(text: str) -> str:
    text = _TAG_RE.sub(" ", text or "")
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
    )
    return re.sub(r"\s+", " ", text).strip()


def parse_detail(html: str) -> dict:
    """解析 365area 详情页，返回结构化税则字段。"""
    rows: dict[str, str] = {}
    for label, value in _ROW_RE.findall(html):
        label = _clean(label)
        if label and label not in rows:
            rows[label] = _clean(value)
    if not rows.get("商品编码"):
        return {}
    chapter = re.search(r"章节归属：.*?>([^<]*第[^<]*章[^<]*)<", html)
    section = re.search(r"归属分类：.*?>([^<]*类[^<]*)<", html)
    supervision = re.search(r"海关监管条件&nbsp;「([^」]*)」", html)
    quarantine = re.search(r"HS法定检验检疫&nbsp;「([^」]*)」", html)
    deprecated = "已作废" in html
    recommend = re.search(r"推荐查询:\s*(\d+)", html)
    code = rows["商品编码"].replace(".", "")
    return {
        "code": code,
        "code_formatted": rows["商品编码"],
        "name": rows.get("商品名称", ""),
        "description": rows.get("商品描述", ""),
        "english_name": rows.get("英文名称", ""),
        "declaration_elements": rows.get("申报要素", ""),
        "unit_1": rows.get("法定第一单位", ""),
        "unit_2": rows.get("法定第二单位", ""),
        "mfn_rate_raw": rows.get("最惠国(%)", ""),
        "general_rate_raw": rows.get("进口普通(%)", ""),
        "export_rate_raw": rows.get("出口从价关税率", ""),
        "vat_rate_raw": rows.get("增值税率", ""),
        "rebate_rate_raw": rows.get("退税率(%)", ""),
        "consumption_tax_raw": rows.get("消费税率", ""),
        "supervision_conditions": (supervision.group(1).strip() if supervision else ""),
        "quarantine_conditions": (quarantine.group(1).strip() if quarantine else ""),
        "chapter": _clean(chapter.group(1)) if chapter else "",
        "section": _clean(section.group(1)) if section else "",
        "deprecated": deprecated,
        "recommended_code": recommend.group(1) if recommend else None,
    }


def parse_search(html: str) -> list[dict]:
    out = []
    for m in re.finditer(
        r'<td data-title="HS编码"><a href="[^"]*/detail/(\d+)"><b>([^<]+)</b></a>(.*?)</td>\s*'
        r'<td data-title="品名">(.*?)</td>',
        html,
        re.S,
    ):
        code, formatted, rest, name_html = m.groups()
        english = re.search(r"\[([^\]]+)\]", name_html)
        out.append(
            {
                "code": code,
                "code_formatted": _clean(formatted),
                "name": _clean(re.sub(r"<br\s*/?>.*", "", name_html)),
                "english_name": _clean(english.group(1)) if english else "",
                "deprecated": "已作废" in rest,
                "url": f"{BASE}/hscode/detail/{code}",
            }
        )
    if out:
        return out
    # /hscode/key/{kw} 页面结构：<td><a href=...><b>code</b></a></td><td>name</td>
    for m in re.finditer(
        r'<a href="[^"]*/detail/(\d+)"><b>([^<]+)</b></a>\s*</td>\s*<td>(.*?)</td>',
        html,
        re.S,
    ):
        code, formatted, name_html = m.groups()
        english = re.search(r"\[([^\]]+)\]", name_html)
        out.append(
            {
                "code": code,
                "code_formatted": _clean(formatted),
                "name": _clean(re.sub(r"<br\s*/?>.*", "", name_html)).split("[")[0].strip(),
                "english_name": _clean(english.group(1)) if english else "",
                "deprecated": "已作废" in html,
                "url": f"{BASE}/hscode/detail/{code}",
            }
        )
    return out


def _seed() -> list[dict]:
    try:
        return json.loads(Path(SEED).read_text(encoding="utf-8"))
    except Exception:
        return []


def hs_detail(code: str) -> dict:
    """按 HS 编码查询中国税则明细（最惠国/普通/增值税/退税率/监管条件/申报要素）。"""
    code = re.sub(r"\D", "", str(code or ""))
    if not (6 <= len(code) <= 10):
        return fail("HS 编码应为 6–10 位数字", hint="例如 8517130000（智能手机）")
    warnings: list[str] = []
    try:
        html = fetch(DETAIL_URL.format(code=code), cache_ttl=7 * 86400, min_interval=0.8).text
        d = parse_detail(html)
    except Exception as exc:
        d = {}
        warnings.append(f"在线查询失败（{exc}），使用本地种子数据。")
    if not d:
        for row in _seed():
            if row.get("code") == code:
                d = row
                break
    if not d:
        return fail(
            f"未找到编码 {code}",
            source="365area / 本地种子",
            hint="可先用 search_hs('关键词') 找到准确编码；作废编码会给出 recommended_code。",
        )
    if d.get("deprecated"):
        warnings.append(
            f"该编码已作废，建议改用 {d.get('recommended_code') or '上级编码'}。"
        )
    return ok(d, source="365area.com（第三方整理，官方以海关总署/税则委为准）", warnings=warnings or None)


def search_hs(query: str, limit: int = 10) -> dict:
    """按关键词或编码搜索中国 HS 编码。"""
    query = (query or "").strip()
    if not query:
        return fail("query 不能为空", hint="例如：智能手机、锂离子蓄电池、8471")
    limit = max(1, min(int(limit), 50))
    warnings: list[str] = []
    results: list[dict] = []
    try:
        from urllib.parse import quote

        r = fetch(
            f"{BASE}/hscode/key/{quote(query)}",
            headers={"Referer": BASE + "/hscode/"},
            cache_ttl=86400,
            min_interval=0.8,
        )
        results = parse_search(r.text)
    except Exception as exc:
        warnings.append(f"在线搜索失败（{exc}），使用本地种子数据。")
    # 合并本地热门种子（365area 关键词搜索是字面匹配，种子可兜底常见叫法，如"锂电池"）
    q = query.lower()
    seen_codes = {r["code"] for r in results}
    seed_hits = []
    for row in _seed():
        if row["code"] in seen_codes:
            continue
        if q in row.get("name", "").lower() or q in row.get("english_name", "").lower() or q in row.get("code", ""):
            seed_hits.append(
                {
                    "code": row["code"],
                    "code_formatted": row.get("code_formatted", row["code"]),
                    "name": row.get("name", ""),
                    "english_name": row.get("english_name", ""),
                    "deprecated": row.get("deprecated", False),
                    "url": DETAIL_URL.format(code=row["code"]),
                }
            )
    results = seed_hits + results
    return ok(
        {"query": query, "returned": len(results[:limit]), "items": results[:limit]},
        source="365area.com HS 查询（第三方）",
        warnings=warnings or None,
    )


def _rate(raw: str) -> float | None:
    """把 '10%' / '0' 解析成 0.10；'1.52元/升' / '-' / '' 返回 None（从价计算不适用）。"""
    raw = (raw or "").strip().replace("%", "")
    if not raw or raw in {"-", "—", "无"}:
        return None
    try:
        v = float(raw)
    except ValueError:
        return None
    return v / 100.0


def _specific_amount(raw: str) -> float | None:
    m = re.search(r"([0-9.]+)\s*元", raw or "")
    return float(m.group(1)) if m else None


def duty_calc(code: str, amount: float, mode: str = "import", quantity: float | None = None,
              rate_type: str = "mfn") -> dict:
    """税费测算。

    Args:
        code: HS 编码
        amount: import 时为 CIF 完税价格（人民币元）；export 时为 FOB 金额（人民币元）
        mode: import 进口 | export 出口退税
        quantity: 数量（用于从量消费税，如 1.52 元/升）
        rate_type: mfn 最惠国（默认） | general 普通税率
    """
    if amount <= 0:
        return fail("amount 必须为正数")
    d = hs_detail(code)
    if not d.get("ok"):
        return d
    row = d["data"]
    warnings: list[str] = list(d.get("warnings") or [])
    if row.get("deprecated"):
        warnings.append("编码已作废，测算结果仅供参考。")
    mfn = _rate(row.get("mfn_rate_raw", ""))
    general = _rate(row.get("general_rate_raw", ""))
    vat = _rate(row.get("vat_rate_raw", ""))
    rebate = _rate(row.get("rebate_rate_raw", ""))

    if mode == "export":
        if rebate is None:
            return fail("该编码没有可用的出口退税率", source=d["source"])
        rebate_amount = round(amount * rebate, 2)
        return ok(
            {
                "code": row["code"],
                "name": row["name"],
                "mode": "export",
                "fob_cny": amount,
                "rebate_rate": rebate,
                "rebate_amount": rebate_amount,
                "net_cost_cny": round(amount - rebate_amount, 2),
            },
            source=d["source"],
            warnings=warnings or None,
        )

    # import
    rate = general if rate_type == "general" else mfn
    if rate is None:
        return fail("该编码缺少可用的从价税率", source=d["source"])
    duty = amount * rate
    ct = 0.0
    ct_raw = row.get("consumption_tax_raw", "")
    ct_pct = _rate(ct_raw)
    if ct_raw and ct_pct is None:
        per_unit = _specific_amount(ct_raw)
        if per_unit is not None and quantity:
            ct = per_unit * quantity
        elif per_unit is not None:
            warnings.append(f"消费税为从量税（{ct_raw}），需传 quantity 才能计算，此处按 0 处理。")
    elif ct_pct:
        ct = (amount + duty) * ct_pct / (1 - ct_pct)
    vat_rate = vat if vat is not None else 0.13
    if vat is None:
        warnings.append("未取到增值税率，按 13% 估算。")
    vat_amount = (amount + duty + ct) * vat_rate
    total_tax = duty + ct + vat_amount
    return ok(
        {
            "code": row["code"],
            "name": row["name"],
            "mode": "import",
            "rate_type": rate_type,
            "cif_cny": amount,
            "duty_rate": rate,
            "duty_cny": round(duty, 2),
            "consumption_tax_cny": round(ct, 2),
            "vat_rate": vat_rate,
            "vat_cny": round(vat_amount, 2),
            "total_tax_cny": round(total_tax, 2),
            "landed_cost_cny": round(amount + total_tax, 2),
            "assumptions": [
                "以 CIF 完税价格 × 从价税率计算关税；增值税 =（完税价格 + 关税 + 消费税）× 增值税率",
                "未考虑自贸协定优惠税率、反倾销/反补贴税、消费税从量税（未传 quantity 时）",
            ],
        },
        source=d["source"],
        warnings=warnings or None,
    )


def trade_stats(hs_code: str, reporter: str = "CHN", partner: str = "WLD",
                period: str = "2024", flow: str = "X") -> dict:
    """中国（或其它报告国）某 HS 6 位商品的年度进出口额（UN Comtrade 预览接口）。

    Args:
        hs_code: HS 编码（6 位或更长，自动截取前 6 位）
        reporter: 报告国 ISO3 或 M49 数字码，默认 CHN
        partner: 伙伴国，WLD=全球
        period: 年份，如 "2024"
        flow: X 出口 | M 进口
    """
    try:
        rows = _comtrade.query_trade(hs_code, reporter, partner, period, flow)
    except Exception as exc:
        return fail(f"UN Comtrade 请求失败：{exc}", source="comtradeapi.un.org")
    return ok(
        {"hs6": re.sub(r"\D", "", str(hs_code))[:6], "reporter": reporter, "partner": partner,
         "period": str(period), "flow": flow.upper(), "rows": rows},
        source="UN Comtrade public preview API",
        warnings=["预览接口返回的是年度数据、HS 6 位口径；中国 8/10 位编码自动截取前 6 位。"],
    )


TOOLS = {
    "search_hs": search_hs,
    "hs_detail": hs_detail,
    "duty_calc": duty_calc,
    "trade_stats": trade_stats,
}


def build():
    mcp = make_server(
        "cn-tariff",
        "中国 HS 归类 / 关税 / 进出口：按关键词搜编码、查税则明细（最惠国/普通/增值税/退税率/监管条件/申报要素）、"
        "进口税费与出口退税测算、UN Comtrade 年度进出口额。",
        8012,
    )
    for name, fn in TOOLS.items():
        mcp.add_tool(fn, name=name)
    return mcp


if __name__ == "__main__":
    run(build(), 8012)
