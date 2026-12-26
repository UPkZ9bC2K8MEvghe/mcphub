"""全球临床与药品审批 MCP：ClinicalTrials.gov v2 + openFDA + PubMed（全部免 Key）。"""

from __future__ import annotations

import json
import re
from datetime import datetime

from ..envelope import fail, ok
from ..http import fetch, get_json
from ..server import make_server, run

CTGOV = "https://clinicaltrials.gov/api/v2/studies"
OPENFDA = "https://api.fda.gov"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

STUDY_FIELDS = ",".join(
    [
        "NCTId", "BriefTitle", "OverallStatus", "Phase", "LeadSponsorName",
        "EnrollmentCount", "StartDate", "CompletionDate", "Condition",
        "InterventionName", "StudyType", "LocationCountry",
    ]
)

STATUS_MAP = {
    "recruiting": "RECRUITING",
    "active": "ACTIVE_NOT_RECRUITING",
    "completed": "COMPLETED",
    "terminated": "TERMINATED",
    "withdrawn": "WITHDRAWN",
    "not_yet": "NOT_YET_RECRUITING",
    "enrolling": "ENROLLING_BY_INVITATION",
}
PHASE_MAP = {
    "1": "PHASE1", "1a": "EARLY_PHASE1", "early": "EARLY_PHASE1",
    "2": "PHASE2", "3": "PHASE3", "4": "PHASE4", "na": "NA",
}


def _norm_study(s: dict) -> dict:
    p = s.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    sponsor = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    design = p.get("designModule", {})
    cond = p.get("conditionsModule", {}).get("conditions", [])
    inter = [i.get("name") for i in p.get("armsInterventionsModule", {}).get("interventions", [])]
    countries = [l.get("country") for l in p.get("contactsLocationsModule", {}).get("locations", [])]
    return {
        "nct_id": ident.get("nctId"),
        "title": ident.get("briefTitle"),
        "status": status.get("overallStatus"),
        "phases": design.get("phases", []),
        "sponsor": sponsor.get("name"),
        "enrollment": (design.get("enrollmentInfo") or {}).get("count"),
        "start_date": (status.get("startDateStruct") or {}).get("date"),
        "completion_date": (status.get("completionDateStruct") or {}).get("date"),
        "conditions": cond[:8],
        "interventions": [x for x in inter if x][:8],
        "countries": sorted({c for c in countries if c})[:10],
    }


def search_trials(condition: str | None = None, intervention: str | None = None, term: str | None = None,
                  status: str | None = None, phase: str | None = None, country: str | None = None,
                  limit: int = 10) -> dict:
    """检索 ClinicalTrials.gov 试验。

    Args:
        condition: 适应症，如 "melanoma"
        intervention: 干预/药名，如 "pembrolizumab"
        term: 通用关键词
        status: recruiting | active | completed | terminated | withdrawn | not_yet
        phase: 1 | 2 | 3 | 4 | early | na
        country: 国家名（本地过滤），如 "China"
        limit: 条数（≤50）
    """
    if not any([condition, intervention, term]):
        return fail("至少提供 condition / intervention / term 之一", hint="例如 condition='lung cancer'")
    limit = max(1, min(int(limit), 50))
    params: dict = {"pageSize": limit, "fields": STUDY_FIELDS}
    if condition:
        params["query.cond"] = condition
    if intervention:
        params["query.intr"] = intervention
    if term:
        params["query.term"] = term
    if status:
        params["filter.overallStatus"] = STATUS_MAP.get(status.lower(), status.upper())
    if phase:
        params["filter.phase"] = PHASE_MAP.get(str(phase).lower(), str(phase).upper())
    try:
        data = get_json(CTGOV, params=params, cache_ttl=3600)
    except Exception as exc:
        return fail(f"ClinicalTrials.gov 请求失败：{exc}", source="clinicaltrials.gov")
    items = [_norm_study(s) for s in data.get("studies", [])]
    if country:
        items = [i for i in items if any(country.lower() in (c or "").lower() for c in i["countries"])]
    return ok(
        {"query": {"condition": condition, "intervention": intervention, "term": term,
                   "status": status, "phase": phase, "country": country},
         "returned": len(items), "items": items},
        source="ClinicalTrials.gov API v2",
    )


def trial_detail(nct_id: str) -> dict:
    """获取单个试验详情（NCT 号）。"""
    nct = (nct_id or "").strip().upper()
    if not re.fullmatch(r"NCT\d{8}", nct):
        return fail("nct_id 格式应为 NCT + 8 位数字", hint="例如 NCT04140526")
    try:
        s = get_json(f"{CTGOV}/{nct}", cache_ttl=86400)
    except Exception as exc:
        return fail(f"ClinicalTrials.gov 请求失败：{exc}", source="clinicaltrials.gov")
    p = s.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    desc = p.get("descriptionModule", {})
    elig = p.get("eligibilityModule", {})
    locs = p.get("contactsLocationsModule", {}).get("locations", [])
    design = p.get("designModule", {})
    return ok(
        {
            "nct_id": nct,
            "title": ident.get("briefTitle"),
            "official_title": ident.get("officialTitle"),
            "status": (p.get("statusModule") or {}).get("overallStatus"),
            "sponsor": ((p.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {}).get("name"),
            "phases": design.get("phases", []),
            "enrollment": (design.get("enrollmentInfo") or {}).get("count"),
            "conditions": (p.get("conditionsModule") or {}).get("conditions", []),
            "brief_summary": (desc.get("briefSummary") or "")[:1200],
            "eligibility": (elig.get("eligibilityCriteria") or "")[:800],
            "sex": elig.get("sex"),
            "min_age": elig.get("minimumAge"),
            "max_age": elig.get("maximumAge"),
            "countries": sorted({l.get("country") for l in locs if l.get("country")}),
            "sites": len(locs),
        },
        source="ClinicalTrials.gov API v2",
    )


def trial_landscape(condition: str, intervention: str | None = None,
                    max_studies: int = 300) -> dict:
    """竞争格局：按分期/状态/年份/申办方/国家聚合试验数量。"""
    condition = (condition or "").strip()
    if not condition:
        return fail("condition 不能为空", hint="例如 melanoma")
    max_studies = max(20, min(int(max_studies), 1000))
    params: dict = {"query.cond": condition, "pageSize": 200, "fields": STUDY_FIELDS}
    if intervention:
        params["query.intr"] = intervention
    studies: list[dict] = []
    token = None
    try:
        while len(studies) < max_studies:
            if token:
                params["pageToken"] = token
            data = get_json(CTGOV, params=params, cache_ttl=3600)
            studies.extend(data.get("studies", []))
            token = data.get("nextPageToken")
            if not token:
                break
    except Exception as exc:
        if not studies:
            return fail(f"ClinicalTrials.gov 请求失败：{exc}", source="clinicaltrials.gov")

    items = [_norm_study(s) for s in studies]

    def top(key_fn, n=10):
        counts: dict[str, int] = {}
        for it in items:
            for k in key_fn(it):
                if k:
                    counts[str(k)] = counts.get(str(k), 0) + 1
        return sorted(({"key": k, "count": v} for k, v in counts.items()), key=lambda x: -x["count"])[:n]

    def years(it):
        v = it.get("start_date")
        return [v[:4]] if v and len(v) >= 4 else []

    return ok(
        {
            "condition": condition,
            "intervention": intervention,
            "total_scanned": len(items),
            "by_phase": top(lambda i: i["phases"] or ["NA"]),
            "by_status": top(lambda i: [i["status"]]),
            "by_start_year": sorted(top(years, 12), key=lambda x: x["key"]),
            "top_sponsors": top(lambda i: [i["sponsor"]]),
            "top_countries": top(lambda i: i["countries"]),
            "recent_trials": sorted(items, key=lambda x: x.get("start_date") or "", reverse=True)[:10],
        },
        source="ClinicalTrials.gov API v2",
        warnings=[f"基于最多 {max_studies} 条试验的聚合，非全库。"],
    )


def drug_approvals(query: str, limit: int = 5) -> dict:
    """查询 FDA 药品批准信息（Drugs@FDA）。"""
    query = (query or "").strip()
    if not query:
        return fail("query 不能为空", hint="例如 Keytruda 或 pembrolizumab")
    q = re.sub(r'["\\]', "", query)
    search = f'openfda.brand_name:"{q}" OR openfda.generic_name:"{q}"'
    try:
        data = get_json(
            f"{OPENFDA}/drug/drugsfda.json",
            params={"search": search, "limit": max(1, min(int(limit), 20))},
            cache_ttl=86400,
        )
    except Exception as exc:
        return fail(f"openFDA 请求失败：{exc}", source="api.fda.gov")
    items = []
    for r in data.get("results", []):
        openfda = r.get("openfda", {})
        products = r.get("products", [])
        subs = r.get("submissions", [])
        latest = max(subs, key=lambda s: s.get("submission_status_date", ""), default={})
        items.append(
            {
                "application_number": r.get("application_number"),
                "sponsor": r.get("sponsor_name"),
                "brand_names": openfda.get("brand_name", [])[:5],
                "generic_names": openfda.get("generic_name", [])[:5],
                "products": [
                    {"brand": p.get("brand_name"), "dosage": p.get("dosage_form"),
                     "route": p.get("route"), "marketing_status": p.get("marketing_status")}
                    for p in products[:5]
                ],
                "latest_submission": {
                    "type": latest.get("submission_type"),
                    "status": latest.get("submission_status"),
                    "date": latest.get("submission_status_date"),
                },
            }
        )
    return ok(
        {"query": query, "returned": len(items), "items": items,
         "last_updated": (data.get("meta") or {}).get("last_updated")},
        source="openFDA drugsfda",
        warnings=[(data.get("meta") or {}).get("disclaimer", "")][:1] or None,
    )


def safety_recalls(query: str, limit: int = 5) -> dict:
    """查询 FDA 药品/器械召回与执法记录。"""
    query = (query or "").strip()
    if not query:
        return fail("query 不能为空", hint="例如 losartan")
    q = re.sub(r'["\\]', "", query)
    search = f'product_description:"{q}"'
    try:
        data = get_json(
            f"{OPENFDA}/drug/enforcement.json",
            params={"search": search, "limit": max(1, min(int(limit), 20))},
            cache_ttl=86400,
        )
    except Exception as exc:
        return fail(f"openFDA 请求失败：{exc}", source="api.fda.gov")
    items = [
        {
            "recall_number": r.get("recall_number"),
            "recalling_firm": r.get("recalling_firm"),
            "product_description": (r.get("product_description") or "")[:200],
            "reason": (r.get("reason_for_recall") or "")[:200],
            "classification": r.get("classification"),
            "status": r.get("status"),
            "initiated": r.get("recall_initiation_date"),
            "reported": r.get("report_date"),
        }
        for r in data.get("results", [])
    ]
    return ok({"query": query, "returned": len(items), "items": items}, source="openFDA enforcement")


def literature_search(term: str, limit: int = 5, sort: str = "relevance") -> dict:
    """PubMed 文献检索（esearch + esummary）。"""
    term = (term or "").strip()
    if not term:
        return fail("term 不能为空", hint="例如 pembrolizumab resistance")
    limit = max(1, min(int(limit), 20))
    try:
        ids = get_json(
            f"{EUTILS}/esearch.fcgi",
            params={"db": "pubmed", "term": term, "retmax": limit, "retmode": "json", "sort": sort},
            cache_ttl=3600,
        )
        uids = ids.get("esearchresult", {}).get("idlist", [])
        if not uids:
            return ok({"term": term, "count": 0, "items": []}, source="PubMed E-utilities")
        summ = get_json(
            f"{EUTILS}/esummary.fcgi",
            params={"db": "pubmed", "id": ",".join(uids), "retmode": "json"},
            cache_ttl=3600,
        )
    except Exception as exc:
        return fail(f"PubMed 请求失败：{exc}", source="eutils.ncbi.nlm.nih.gov")
    result = summ.get("result", {})
    items = []
    for uid in uids:
        r = result.get(uid) or {}
        items.append(
            {
                "pmid": uid,
                "title": r.get("title"),
                "journal": r.get("fulljournalname") or r.get("source"),
                "pubdate": r.get("pubdate"),
                "authors": [a.get("name") for a in (r.get("authors") or [])[:5]],
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/",
            }
        )
    return ok(
        {"term": term, "total_hits": ids.get("esearchresult", {}).get("count"), "items": items},
        source="PubMed E-utilities",
    )


TOOLS = {
    "search_trials": search_trials,
    "trial_detail": trial_detail,
    "trial_landscape": trial_landscape,
    "drug_approvals": drug_approvals,
    "safety_recalls": safety_recalls,
    "literature_search": literature_search,
}


def build():
    mcp = make_server(
        "global-clinical",
        "全球临床与药品审批：ClinicalTrials.gov 试验检索/详情/竞争格局，FDA 药品批准与召回，PubMed 文献。",
        8015,
    )
    for name, fn in TOOLS.items():
        mcp.add_tool(fn, name=name)
    return mcp


if __name__ == "__main__":
    run(build(), 8015)
