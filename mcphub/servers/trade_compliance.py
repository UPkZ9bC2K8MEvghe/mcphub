"""全球贸易合规 MCP：HTS 查码 / 关税测算 / 制裁名单筛查 / 贸易统计。

数据（全部随包，可离线；也可显式刷新）：
- us_hts.jsonl.gz         美国 HTS 全量（4/6/8/10 位，含 general/special/column2 税率）
- us_additional_duties.json   Chapter 99 按国别附加税（301/232 等，含状态与生效日期说明）
- sanctions_seed.jsonl.gz  OFAC SDN + UN 安理会名单（名称/别名/项目/国别）
- 在线：UN Comtrade 预览接口（免 Key）
"""

from __future__ import annotations

import csv
import difflib
import gzip
import io
import json
import re
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from ..config import CACHE_DIR, DATA_DIR
from ..envelope import fail, ok
from ..http import fetch, get_json
from ..server import make_server, run

HTS_FILE = DATA_DIR / "us_hts.jsonl.gz"
DUTIES_FILE = DATA_DIR / "us_additional_duties.json"
SANCTIONS_SEED = DATA_DIR / "sanctions_seed.jsonl.gz"
SANCTIONS_LIVE = CACHE_DIR / "sanctions_live.jsonl.gz"

OFAC_URL = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV"
UN_URL = "https://scsanctions.un.org/resources/xml/en/consolidated.xml"

ORIGIN_NAMES = {
    "CN": "China", "CHN": "China", "中国": "China",
    "US": "United States", "USA": "United States", "美国": "United States",
    "VN": "Vietnam", "越南": "Vietnam", "IN": "India", "印度": "India",
    "MX": "Mexico", "墨西哥": "Mexico", "CA": "Canada", "加拿大": "Canada",
    "DE": "Germany", "德国": "Germany", "JP": "Japan", "日本": "Japan",
    "KR": "Korea, South", "韩国": "Korea, South", "TW": "Taiwan", "台湾": "Taiwan",
    "TH": "Thailand", "泰国": "Thailand", "MY": "Malaysia", "马来西亚": "Malaysia",
    "ID": "Indonesia", "印尼": "Indonesia", "BR": "Brazil", "巴西": "Brazil",
    "TR": "Turkey", "土耳其": "Turkey", "GB": "United Kingdom", "英国": "United Kingdom",
}

# FY2025 常见费用（每年会调整，按需改）
MPF_RATE = 0.003464
MPF_MIN = 32.71
MPF_MAX = 634.61
HMF_RATE = 0.00125


@lru_cache(maxsize=1)
def _hts() -> list[dict]:
    rows: list[dict] = []
    if not HTS_FILE.exists():
        return rows
    with gzip.open(HTS_FILE, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


@lru_cache(maxsize=1)
def _duties() -> list[dict]:
    if not DUTIES_FILE.exists():
        return []
    return json.loads(DUTIES_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _sanctions() -> list[dict]:
    path = SANCTIONS_LIVE if SANCTIONS_LIVE.exists() else SANCTIONS_SEED
    rows: list[dict] = []
    if not path.exists():
        return rows
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _norm_code(code: str) -> str:
    return re.sub(r"\D", "", str(code or ""))


def _fmt_rate(raw: str) -> float | None:
    raw = (raw or "").strip()
    if not raw or raw.lower() in {"free", "none"}:
        return 0.0 if raw.lower() == "free" else None
    m = re.search(r"([0-9.]+)\s*%", raw)
    if m:
        return float(m.group(1)) / 100.0
    return None


def hts_lookup(query: str, limit: int = 10) -> dict:
    """查询美国 HTS 税号（按编码前缀或描述关键词）。

    Args:
        query: 8 位 HTS 编码（如 85076000）或英文关键词（如 lithium battery）
        limit: 返回条数上限
    """
    query = (query or "").strip()
    if not query:
        return fail("query 不能为空", hint="例如 85076000 或 lithium battery")
    limit = max(1, min(int(limit), 50))
    rows = _hts()
    if not rows:
        return fail("HTS 数据集缺失", hint="运行 python scripts/build_data.py 生成 mcphub/data/us_hts.jsonl.gz")
    digits = _norm_code(query)
    hits: list[dict] = []
    if len(digits) >= 4:
        for r in rows:
            if r["digits"].startswith(digits) or r["code"].replace(".", "").startswith(digits):
                hits.append(r)
                if len(hits) >= limit * 3:
                    break
    if not hits:
        tokens = [t for t in re.split(r"\s+", query.lower()) if t]
        for r in rows:
            text = (r.get("description", "") + " " + r.get("full_description", "")).lower()
            if all(t in text for t in tokens):
                hits.append(r)
                if len(hits) >= limit * 4:
                    break
    hits.sort(key=lambda r: (r.get("level", 0), r["digits"]))
    return ok(
        {"query": query, "returned": len(hits[:limit]), "items": hits[:limit]},
        source="USITC HTS（community mirror: checkdutyrates/us-tariff-data）",
    )


def _origin_name(origin: str) -> str:
    o = (origin or "").strip()
    if o in ORIGIN_NAMES:
        return ORIGIN_NAMES[o]
    if o.upper() in ORIGIN_NAMES:
        return ORIGIN_NAMES[o.upper()]
    return o


def additional_duties(origin: str, include_ended: bool = False) -> dict:
    """列出某国在 Chapter 99 下的附加关税项（Section 301/232 等），含生效状态。"""
    country = _origin_name(origin)
    rows = [d for d in _duties() if d["country"].lower() == country.lower()]
    if not include_ended:
        rows = [d for d in rows if not str(d.get("status", "")).lower().startswith("ended")]
    # 同一 heading 只保留一条
    seen: set[str] = set()
    uniq = []
    for d in rows:
        if d["heading"] in seen:
            continue
        seen.add(d["heading"])
        uniq.append(
            {
                "heading": d["heading"],
                "added_percent": float(d["added_percent"]) if d.get("added_percent") not in (None, "") else None,
                "rate_text": d.get("rate_text", ""),
                "status": d.get("status", ""),
                "description": (d.get("description") or "")[:300],
            }
        )
    return ok(
        {"country": country, "count": len(uniq), "items": uniq},
        source="checkdutyrates/us-tariff-data（Chapter 99 by country）",
        warnings=["同一条款只对特定商品/海关编码生效，不能简单相加；请按商品归类确认适用税号。"],
    )


def duty_calc(hts_code: str, value_usd: float, origin: str = "CN", added_percent: float | None = None,
              include_fees: bool = True) -> dict:
    """美国进口关税测算：MFN（HTS general rate）+ 指定附加税 + MPF/HMF。

    Args:
        hts_code: 8 位 HTS 编码（如 85076000）
        value_usd: 报关货值（USD）
        origin: 原产国（ISO2 / 英文名 / 中文名）
        added_percent: 适用的 Chapter 99 附加税率（%）；不传则只算 MFN，并返回可选附加税列表
        include_fees: 是否计入 MPF/HMF（海运进口）
    """
    if value_usd <= 0:
        return fail("value_usd 必须为正数")
    digits = _norm_code(hts_code)
    if len(digits) < 8:
        return fail("hts_code 需要 8 位", hint="例如 85076000；可先 hts_lookup('lithium battery')")
    rows = _hts()
    row = next((r for r in rows if r["digits"] == digits[:8]), None)
    if row is None:
        row = next((r for r in rows if r["digits"].startswith(digits[:6])), None)
    if row is None:
        return fail(f"未找到 HTS {hts_code}", hint="先调用 hts_lookup 确认 8 位编码")
    warnings = []
    mfn = _fmt_rate(row.get("general_rate", ""))
    if mfn is None:
        warnings.append(f"general_rate='{row.get('general_rate')}' 非纯从价税率（可能含从量税），MFN 按 0 处理。")
        mfn = 0.0
    mfn_duty = value_usd * mfn
    added = 0.0
    if added_percent is not None:
        added = value_usd * float(added_percent) / 100.0
    fees = 0.0
    mpf = hmf = 0.0
    if include_fees:
        mpf = min(max(value_usd * MPF_RATE, MPF_MIN), MPF_MAX)
        hmf = value_usd * HMF_RATE
        fees = mpf + hmf
    total = mfn_duty + added
    return ok(
        {
            "hts_code": row["code"],
            "description": row.get("description", ""),
            "origin": _origin_name(origin),
            "value_usd": value_usd,
            "mfn_rate": mfn,
            "mfn_duty_usd": round(mfn_duty, 2),
            "added_percent": added_percent,
            "added_duty_usd": round(added, 2),
            "mpf_usd": round(mpf, 2) if include_fees else 0,
            "hmf_usd": round(hmf, 2) if include_fees else 0,
            "total_duty_usd": round(total, 2),
            "total_landed_usd": round(value_usd + total + fees, 2),
            "assumptions": [
                f"MFN 取 HTS general rate；MPF={MPF_RATE*100:.4f}%（${MPF_MIN}–${MPF_MAX}）；HMF={HMF_RATE*100:.3f}%（海运）",
                "未含反倾销/反补贴税、配额、州税；Chapter 99 附加税需按商品确认后用 added_percent 传入",
            ],
        },
        source="USITC HTS + Chapter 99（community mirror）",
        warnings=warnings or None,
    )


def _norm_name(s: str) -> str:
    s = (s or "").upper()
    s = re.sub(r"[^A-Z0-9\u4e00-\u9fff ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _score(q: str, target: str) -> float:
    if not q or not target:
        return 0.0
    if q == target:
        return 1.0
    qt, tt = set(q.split()), set(target.split())
    if qt and qt == tt:
        return 0.98
    short, long_ = (q, target) if len(q) <= len(target) else (target, q)
    if len(short) >= 5 and len(short) / len(long_) >= 0.55 and short in long_:
        return 0.9
    jac = len(qt & tt) / max(1, len(qt | tt))
    ratio = difflib.SequenceMatcher(None, q, target).ratio()
    return 0.75 * ratio + 0.25 * jac


def sanctions_screen(name: str, threshold: float = 0.82, limit: int = 10) -> dict:
    """在 OFAC SDN + UN 安理会名单中做名称筛查（模糊匹配，含别名）。"""
    name = (name or "").strip()
    if len(name) < 2:
        return fail("name 至少 2 个字符")
    limit = max(1, min(int(limit), 50))
    q = _norm_name(name)
    rows = _sanctions()
    if not rows:
        return fail("制裁名单数据缺失", hint="运行 python scripts/build_data.py 或 sanctions_refresh()")
    scored = []
    for r in rows:
        best = _score(q, _norm_name(r.get("name", "")))
        for alias in r.get("aliases", [])[:8]:
            best = max(best, _score(q, _norm_name(alias)))
        if best >= threshold:
            scored.append((best, r))
    scored.sort(key=lambda x: -x[0])
    matches = []
    for s, r in scored[:limit]:
        matches.append(
            {
                "score": round(s, 3),
                "name": r.get("name"),
                "aliases": r.get("aliases", [])[:5],
                "type": r.get("type"),
                "program": r.get("program"),
                "country": r.get("country"),
                "listed_on": r.get("listed_on"),
                "id": r.get("id"),
                "source": r.get("source"),
            }
        )
    return ok(
        {"query": name, "threshold": threshold, "match_count": len(matches), "matches": matches},
        source="OFAC SDN + UN Security Council Consolidated List",
        warnings=["结果为名称模糊匹配，需结合出生日期/地址/证件号人工复核；不构成合规结论。"],
    )


def sanctions_refresh() -> dict:
    """从 OFAC 与 UN 官方源重新拉取名单并写入本地缓存（较慢，约 1–3 分钟）。"""
    from ..config import CACHE_DIR as _C

    rows: list[dict] = []
    warnings: list[str] = []
    try:
        ofac = fetch(OFAC_URL, cache_ttl=0, timeout=120, retries=1, min_interval=0).text
        reader = csv.reader(io.StringIO(ofac))
        n = 0
        for r in reader:
            if len(r) < 4:
                continue
            rows.append(
                {
                    "source": "OFAC SDN",
                    "id": r[0].strip(),
                    "name": r[1].strip(),
                    "type": r[2].strip(),
                    "program": r[3].strip(),
                    "country": "",
                    "listed_on": "",
                    "aliases": [],
                }
            )
            n += 1
        if n == 0:
            warnings.append("OFAC 返回 0 条")
    except Exception as exc:
        warnings.append(f"OFAC 拉取失败：{exc}")
    try:
        xml_text = fetch(UN_URL, cache_ttl=0, timeout=120, retries=1, min_interval=0).text
        root = ET.fromstring(xml_text)

        def text_of(el, tag):
            node = el.find(tag)
            return (node.text or "").strip() if node is not None else ""

        for el in root.findall(".//INDIVIDUAL"):
            name = " ".join(filter(None, [text_of(el, "FIRST_NAME"), text_of(el, "SECOND_NAME"), text_of(el, "THIRD_NAME"), text_of(el, "FOURTH_NAME")]))
            aliases = [a.findtext("ALIAS_NAME", "").strip() for a in el.findall("INDIVIDUAL_ALIAS")][:8]
            rows.append(
                {
                    "source": "UN Consolidated",
                    "id": text_of(el, "REFERENCE_NUMBER") or text_of(el, "DATAID"),
                    "name": name,
                    "type": "individual",
                    "program": text_of(el, "UN_LIST_TYPE"),
                    "country": el.findtext("NATIONALITY/VALUE", "").strip(),
                    "listed_on": text_of(el, "LISTED_ON"),
                    "aliases": [a for a in aliases if a],
                }
            )
        for el in root.findall(".//ENTITY"):
            aliases = [a.findtext("ALIAS_NAME", "").strip() for a in el.findall("ENTITY_ALIAS")][:8]
            rows.append(
                {
                    "source": "UN Consolidated",
                    "id": text_of(el, "REFERENCE_NUMBER") or text_of(el, "DATAID"),
                    "name": text_of(el, "FIRST_NAME"),
                    "type": "entity",
                    "program": text_of(el, "UN_LIST_TYPE"),
                    "country": "",
                    "listed_on": text_of(el, "LISTED_ON"),
                    "aliases": [a for a in aliases if a],
                }
            )
    except Exception as exc:
        warnings.append(f"UN 拉取失败：{exc}")
    if not rows:
        return fail("刷新失败：" + "; ".join(warnings), source="OFAC / UN")
    _C.mkdir(parents=True, exist_ok=True)
    with gzip.open(SANCTIONS_LIVE, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    _sanctions.cache_clear()
    return ok(
        {"written": len(rows), "path": str(SANCTIONS_LIVE), "sources": ["OFAC SDN", "UN Consolidated"]},
        source="OFAC SDN + UN Consolidated List",
        warnings=warnings or None,
    )


def trade_stats(hs_code: str, reporter: str = "CHN", partner: str = "USA",
                period: str = "2024", flow: str = "X") -> dict:
    """UN Comtrade 年度贸易额（HS 6 位）。"""
    from . import _comtrade

    digits = re.sub(r"\D", "", str(hs_code or ""))
    if len(digits) < 6:
        return fail("hs_code 至少 6 位", hint="例如 850760")
    try:
        rows = _comtrade.query_trade(hs_code, reporter, partner, period, flow)
    except Exception as exc:
        return fail(f"UN Comtrade 请求失败：{exc}", source="comtradeapi.un.org")
    return ok(
        {"hs6": digits[:6], "reporter": reporter, "partner": partner, "period": str(period),
         "flow": flow.upper(), "rows": rows},
        source="UN Comtrade public preview API",
    )


TOOLS = {
    "hts_lookup": hts_lookup,
    "additional_duties": additional_duties,
    "duty_calc": duty_calc,
    "sanctions_screen": sanctions_screen,
    "sanctions_refresh": sanctions_refresh,
    "trade_stats": trade_stats,
}


def build():
    mcp = make_server(
        "trade-compliance",
        "全球贸易合规：美国 HTS 查码、MFN+Chapter 99 附加税测算、OFAC/UN 制裁名单模糊筛查、UN Comtrade 贸易统计。",
        8013,
    )
    for name, fn in TOOLS.items():
        mcp.add_tool(fn, name=name)
    return mcp


if __name__ == "__main__":
    run(build(), 8013)
