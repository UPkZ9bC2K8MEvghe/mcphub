"""UN Comtrade 公共预览接口封装（免 Key，年度 HS 6 位）。"""

from __future__ import annotations

import json
import re
from functools import lru_cache

from ..config import DATA_DIR
from ..http import get_json

URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

ALIASES = {
    "中国": "CHN", "美国": "USA", "日本": "JPN", "韩国": "KOR", "德国": "DEU",
    "法国": "FRA", "英国": "GBR", "意大利": "ITA", "荷兰": "NLD", "越南": "VNM",
    "印度": "IND", "泰国": "THA", "马来西亚": "MYS", "印尼": "IDN", "印度尼西亚": "IDN",
    "菲律宾": "PHL", "新加坡": "SGP", "香港": "HKG", "台湾": "TWN", "俄罗斯": "RUS",
    "澳大利亚": "AUS", "巴西": "BRA", "墨西哥": "MEX", "加拿大": "CAN", "沙特": "SAU",
    "阿联酋": "ARE", "土耳其": "TUR", "南非": "ZAF", "波兰": "POL", "比利时": "BEL",
    "西班牙": "ESP", "全球": "WLD", "世界": "WLD", "world": "WLD",
}


@lru_cache(maxsize=1)
def _tables() -> tuple[dict[str, int], dict[int, dict]]:
    path = DATA_DIR / "comtrade_partners.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        rows = []
    by_iso: dict[str, int] = {}
    by_id: dict[int, dict] = {}
    for r in rows:
        by_id[r["id"]] = r
        iso = (r.get("iso3") or "").upper()
        if not iso:
            continue
        if iso == "W00":
            iso = "WLD"
        prev = by_iso.get(iso)
        current_ok = "(" not in (r.get("name") or "")
        if prev is None:
            by_iso[iso] = r["id"]
            continue
        prev_ok = "(" not in (by_id[prev].get("name") or "")
        # 同一 ISO3 有多条（历史编码/地区合并）时：优先名称不带括号的，且取较大 id（现行编码）
        if (current_ok and not prev_ok) or (current_ok == prev_ok and r["id"] > prev):
            by_iso[iso] = r["id"]
    return by_iso, by_id


def resolve_code(value: str) -> int | None:
    """ISO3 / ISO2 / 中文名 / 数字码 → Comtrade 数字码。"""
    if value is None:
        return None
    v = str(value).strip()
    if v.isdigit():
        return int(v)
    by_iso, _ = _tables()
    iso = ALIASES.get(v) or ALIASES.get(v.lower()) or v.upper()
    if iso in by_iso:
        return by_iso[iso]
    # 允许直接传英文国名（精确匹配）
    _, by_id = _tables()
    for r in by_id.values():
        if (r.get("name") or "").lower() == v.lower():
            return r["id"]
    return None


def name_of(code: int) -> str:
    _, by_id = _tables()
    r = by_id.get(code)
    if not r:
        return str(code)
    if r.get("is_group") and r.get("name") == "World":
        return "全球"
    return r.get("name") or str(code)


def query_trade(hs_code: str, reporter: str, partner: str, period: str, flow: str) -> list[dict]:
    digits = re.sub(r"\D", "", str(hs_code or ""))
    if len(digits) < 6:
        raise ValueError("hs_code 至少 6 位")
    rep, par = resolve_code(reporter), resolve_code(partner)
    if rep is None or par is None:
        raise ValueError("reporter/partner 无法识别（可用 ISO3、中文名或 Comtrade 数字码）")
    flow = flow.upper()
    if flow not in {"X", "M"}:
        raise ValueError("flow 只能是 X（出口）或 M（进口）")
    data = get_json(
        URL,
        params={"reporterCode": rep, "period": str(period), "partnerCode": par,
                "flowCode": flow, "cmdCode": digits[:6]},
        cache_ttl=86400,
    )
    rows = []
    for r in data.get("data", []):
        rows.append(
            {
                "reporter": name_of(r.get("reporterCode")),
                "partner": name_of(r.get("partnerCode")),
                "flow": "出口" if r.get("flowCode") == "X" else "进口",
                "period": r.get("period"),
                "hs6": r.get("cmdCode"),
                "trade_value_usd": r.get("primaryValue"),
                "net_weight_kg": r.get("netWgt"),
                "quantity": r.get("qty"),
            }
        )
    return rows
