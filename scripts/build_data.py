"""构建随包数据：

1. mcphub/data/us_hts.jsonl.gz        <- checkdutyrates/us-tariff-data (hts.csv)
2. mcphub/data/us_additional_duties.json <- checkdutyrates/us-tariff-data (additional_duties.csv)
3. mcphub/data/sanctions_seed.jsonl.gz   <- OFAC SDN + UN Consolidated List
4. mcphub/data/cn_hs_seed.json           <- 365area 热门 HS 编码详情
5. mcphub/data/patent_seed.json          <- 本地示例专利（sample=true）

用法：python scripts/build_data.py [--skip-cn] [--skip-sanctions]
原始文件优先从 %TEMP% 读取，不存在则从 jsDelivr 下载。
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "mcphub" / "data"
TMP = Path(os.environ.get("TEMP", "/tmp"))
DATA.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36"
CTX = ssl._create_unverified_context()


def http_get(url: str, timeout: int = 180) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read()


def ensure_local(name: str, cdn_url: str) -> Path:
    p = TMP / name
    if not p.exists() or p.stat().st_size < 1000:
        print(f"[download] {cdn_url}")
        p.write_bytes(http_get(cdn_url))
    return p


def build_hts():
    src = ensure_local("hts_head.csv", "https://cdn.jsdelivr.net/gh/checkdutyrates/us-tariff-data@main/data/hts.csv")
    out = DATA / "us_hts.jsonl.gz"
    n = 0
    with open(src, encoding="utf-8-sig", errors="ignore", newline="") as f, gzip.open(out, "wt", encoding="utf-8") as g:
        for row in csv.DictReader(f):
            rec = {
                "code": row["hts_code"],
                "digits": row["digits"],
                "chapter": row["chapter"],
                "level": int(row["level"]) if row.get("level", "").isdigit() else 0,
                "description": row.get("description", ""),
                "full_description": row.get("full_description", ""),
                "unit": row.get("unit", ""),
                "general_rate": row.get("general_rate", ""),
                "special_rate": row.get("special_rate", ""),
                "column2_rate": row.get("column2_rate", ""),
            }
            g.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    print(f"[hts] {n} rows -> {out.name} ({out.stat().st_size/1024:.0f} KB)")


def build_duties():
    src = ensure_local("add_duties.csv", "https://cdn.jsdelivr.net/gh/checkdutyrates/us-tariff-data@main/data/additional_duties.csv")
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig", errors="ignore", newline="")))
    out = DATA / "us_additional_duties.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[duties] {len(rows)} rows -> {out.name} ({out.stat().st_size/1024:.0f} KB)")


def build_sanctions():
    sdn = ensure_local("sdn_test.csv", "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV")
    un = ensure_local("un_test.xml", "https://scsanctions.un.org/resources/xml/en/consolidated.xml")
    rows: list[dict] = []
    with open(sdn, encoding="latin-1", errors="ignore", newline="") as f:
        for r in csv.reader(f):
            if len(r) < 4:
                continue
            rows.append({
                "source": "OFAC SDN", "id": r[0].strip(), "name": r[1].strip(),
                "type": r[2].strip(), "program": r[3].strip(),
                "country": "", "listed_on": "", "aliases": [],
            })
    root = ET.parse(un).getroot()

    def t(el, tag):
        return (el.findtext(tag) or "").strip()

    for el in root.findall(".//INDIVIDUAL"):
        name = " ".join(x for x in [t(el, "FIRST_NAME"), t(el, "SECOND_NAME"), t(el, "THIRD_NAME"), t(el, "FOURTH_NAME")] if x)
        rows.append({
            "source": "UN Consolidated", "id": t(el, "REFERENCE_NUMBER") or t(el, "DATAID"),
            "name": name, "type": "individual", "program": t(el, "UN_LIST_TYPE"),
            "country": t(el, "NATIONALITY/VALUE"), "listed_on": t(el, "LISTED_ON"),
            "aliases": [a.findtext("ALIAS_NAME", "").strip() for a in el.findall("INDIVIDUAL_ALIAS")][:8],
        })
    for el in root.findall(".//ENTITY"):
        rows.append({
            "source": "UN Consolidated", "id": t(el, "REFERENCE_NUMBER") or t(el, "DATAID"),
            "name": t(el, "FIRST_NAME"), "type": "entity", "program": t(el, "UN_LIST_TYPE"),
            "country": "", "listed_on": t(el, "LISTED_ON"),
            "aliases": [a.findtext("ALIAS_NAME", "").strip() for a in el.findall("ENTITY_ALIAS")][:8],
        })
    out = DATA / "sanctions_seed.jsonl.gz"
    with gzip.open(out, "wt", encoding="utf-8") as g:
        for r in rows:
            g.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[sanctions] {len(rows)} rows -> {out.name} ({out.stat().st_size/1024:.0f} KB)")


_ROW_RE = re.compile(r"<tr>\s*<td[^>]*>\s*([^<]+?)\s*</td>\s*<td[^>]*>(.*?)</td>\s*</tr>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    s = _TAG_RE.sub(" ", s or "").replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", s).strip()


def _parse_detail(html: str) -> dict:
    rows = {}
    for label, value in _ROW_RE.findall(html):
        label = _clean(label)
        if label and label not in rows:
            rows[label] = _clean(value)
    if not rows.get("商品编码"):
        return {}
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
        "deprecated": "已作废" in html,
    }


HOT_KEYWORDS = [
    "智能手机", "锂离子蓄电池", "药品", "小轿车", "润滑油", "集成电路", "玩具", "运动鞋",
    "家具", "塑料制品", "电缆", "空调", "轮胎", "热轧钢", "纯碱", "精对苯二甲酸", "电视机",
    "充电器", "无人机", "光伏组件", "电动汽车", "医疗器械", "葡萄酒", "咖啡", "牛肉",
    "大米", "化妆品", "箱包", "服装", "玻璃", "铝材", "铜材", "稀土", "化肥", "农药",
    "饲料", "猪肉", "海鲜",
]


def build_cn_seed():
    found: dict[str, dict] = {}
    for kw in HOT_KEYWORDS:
        try:
            data = urllib.parse.urlencode({"namemsg": kw}).encode()
            req = urllib.request.Request(
                "https://www.365area.com/hscode/", data=data,
                headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded",
                         "Referer": "https://www.365area.com/hscode/"},
            )
            html = urllib.request.urlopen(req, timeout=25, context=CTX).read().decode("utf-8", "ignore")
            codes = re.findall(r"/detail/(\d+)\"[^>]*><b>([^<]+)</b></a>", html)
            if not codes:
                continue
            code = codes[0][0]
            if code in found:
                continue
            detail = urllib.request.urlopen(
                urllib.request.Request(f"https://www.365area.com/hscode/detail/{code}", headers={"User-Agent": UA}),
                timeout=25, context=CTX,
            ).read().decode("utf-8", "ignore")
            d = _parse_detail(detail)
            if d and not d.get("deprecated"):
                found[code] = d
                print(f"  + {code} {d['name'][:24]}")
            time.sleep(0.35)
        except Exception as exc:
            print(f"  ! {kw}: {str(exc)[:70]}")
    out = DATA / "cn_hs_seed.json"
    out.write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[cn-hs] {len(found)} codes -> {out.name}")


def build_patent_seed():
    rows = [
        {"patent_id": "SAMPLE-US-0001", "sample": True, "title": "Solid-state battery separator with ceramic coating",
         "abstract": "A solid-state battery cell comprising a ceramic-coated separator and a lithium metal anode, improving thermal stability and cycle life.",
         "assignee": "SAMPLE ENERGY CORP", "assignees": ["SAMPLE ENERGY CORP"], "cpc": ["H01M10/0562", "H01M50/431"],
         "filing_date": "2023-04-12", "grant_date": "2025-02-18", "legal_status": "sample", "provider": "local"},
        {"patent_id": "SAMPLE-US-0002", "sample": True, "title": "Wireless charging coil with ferrite shielding",
         "abstract": "A wireless charging coil assembly including a ferrite shield layer and a thermal spreader for reduced eddy current loss.",
         "assignee": "SAMPLE POWER INC", "assignees": ["SAMPLE POWER INC"], "cpc": ["H02J50/10", "H01F27/36"],
         "filing_date": "2022-09-01", "grant_date": "2024-11-05", "legal_status": "sample", "provider": "local"},
        {"patent_id": "SAMPLE-CN-0003", "sample": True, "title": "Lithium-ion battery thermal management using phase change material",
         "abstract": "A battery module with phase change material and a liquid cooling plate for uniform temperature distribution.",
         "assignee": "SAMPLE BATTERY CO", "assignees": ["SAMPLE BATTERY CO"], "cpc": ["H01M10/613", "H01M10/6556"],
         "filing_date": "2023-08-20", "grant_date": "2025-06-10", "legal_status": "sample", "provider": "local"},
        {"patent_id": "SAMPLE-US-0004", "sample": True, "title": "Monoclonal antibody formulation with reduced viscosity",
         "abstract": "A pharmaceutical formulation comprising a monoclonal antibody and a viscosity-reducing excipient for subcutaneous administration.",
         "assignee": "SAMPLE BIOLOGICS LLC", "assignees": ["SAMPLE BIOLOGICS LLC"], "cpc": ["A61K39/395", "C07K16/28"],
         "filing_date": "2021-03-15", "grant_date": "2024-01-09", "legal_status": "sample", "provider": "local"},
        {"patent_id": "SAMPLE-US-0005", "sample": True, "title": "Semiconductor package with embedded bridge interconnect",
         "abstract": "A semiconductor package comprising an embedded bridge die connecting adjacent chiplets on a substrate.",
         "assignee": "SAMPLE SEMI CORP", "assignees": ["SAMPLE SEMI CORP"], "cpc": ["H01L23/538", "H01L25/065"],
         "filing_date": "2022-01-10", "grant_date": "2024-08-27", "legal_status": "sample", "provider": "local"},
        {"patent_id": "SAMPLE-US-0006", "sample": True, "title": "Autonomous drone obstacle avoidance using stereo vision",
         "abstract": "A drone navigation system that fuses stereo vision depth maps with inertial measurements for obstacle avoidance.",
         "assignee": "SAMPLE ROBOTICS INC", "assignees": ["SAMPLE ROBOTICS INC"], "cpc": ["G05D1/10", "G06T7/593"],
         "filing_date": "2023-02-02", "grant_date": "2025-05-13", "legal_status": "sample", "provider": "local"},
    ]
    out = DATA / "patent_seed.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[patent] {len(rows)} sample records -> {out.name}")


def build_comtrade():
    url = "https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json"
    data = json.loads(http_get(url, timeout=60))
    rows = [
        {
            "id": r["PartnerCode"],
            "iso3": r.get("PartnerCodeIsoAlpha3") or "",
            "iso2": r.get("PartnerCodeIsoAlpha2") or "",
            "name": r.get("PartnerDesc") or r.get("text"),
            "is_group": bool(r.get("isGroup")),
        }
        for r in data["results"]
    ]
    out = DATA / "comtrade_partners.json"
    out.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"[comtrade] {len(rows)} areas -> {out.name}")


if __name__ == "__main__":
    args = set(sys.argv[1:])
    build_hts()
    build_duties()
    build_comtrade()
    if "--skip-sanctions" not in args:
        build_sanctions()
    if "--skip-cn" not in args:
        build_cn_seed()
    build_patent_seed()
