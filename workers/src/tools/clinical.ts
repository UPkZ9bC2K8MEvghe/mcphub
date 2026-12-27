import type { ToolResult } from "../types";
import { clampInt, fail, fetchJson, ok, topCounts } from "../util";

const CTGOV = "https://clinicaltrials.gov/api/v2/studies";
const OPENFDA = "https://api.fda.gov";
const EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils";
const STUDY_FIELDS = [
  "NCTId", "BriefTitle", "OverallStatus", "Phase", "LeadSponsorName",
  "EnrollmentCount", "StartDate", "CompletionDate", "Condition",
  "InterventionName", "StudyType", "LocationCountry",
].join(",");
const STATUS: Record<string, string> = {
  recruiting: "RECRUITING", active: "ACTIVE_NOT_RECRUITING", completed: "COMPLETED",
  terminated: "TERMINATED", withdrawn: "WITHDRAWN", not_yet: "NOT_YET_RECRUITING",
  enrolling: "ENROLLING_BY_INVITATION",
};
const PHASES: Record<string, string> = {
  "1": "PHASE1", "1a": "EARLY_PHASE1", early: "EARLY_PHASE1", "2": "PHASE2",
  "3": "PHASE3", "4": "PHASE4", na: "NA",
};

function normalizeStudy(study: any) {
  const protocol = study.protocolSection ?? {};
  const design = protocol.designModule ?? {};
  return {
    nct_id: protocol.identificationModule?.nctId ?? null,
    title: protocol.identificationModule?.briefTitle ?? null,
    status: protocol.statusModule?.overallStatus ?? null,
    phases: design.phases ?? [],
    sponsor: protocol.sponsorCollaboratorsModule?.leadSponsor?.name ?? null,
    enrollment: design.enrollmentInfo?.count ?? null,
    start_date: protocol.statusModule?.startDateStruct?.date ?? null,
    completion_date: protocol.statusModule?.completionDateStruct?.date ?? null,
    conditions: (protocol.conditionsModule?.conditions ?? []).slice(0, 8),
    interventions: (protocol.armsInterventionsModule?.interventions ?? [])
      .map((item: any) => item?.name).filter(Boolean).slice(0, 8),
    countries: [...new Set((protocol.contactsLocationsModule?.locations ?? [])
      .map((item: any) => item?.country).filter(Boolean))].slice(0, 10),
  };
}

export async function searchTrials(
  condition: string | null,
  intervention: string | null,
  term: string | null,
  status: string | null,
  phase: string | null,
  country: string | null,
  limit = 10,
): Promise<ToolResult> {
  if (!condition && !intervention && !term) {
    return fail("至少提供 condition / intervention / term 之一", { hint: "例如 condition='lung cancer'" }) as ToolResult;
  }
  const max = clampInt(limit, 10, 1, 50);
  const params = new URLSearchParams({ pageSize: String(max), fields: STUDY_FIELDS });
  if (condition) params.set("query.cond", condition);
  if (intervention) params.set("query.intr", intervention);
  if (term) params.set("query.term", term);
  if (status) params.set("filter.overallStatus", STATUS[status.toLowerCase()] ?? status.toUpperCase());
  if (phase) params.set("filter.phase", PHASES[String(phase).toLowerCase()] ?? String(phase).toUpperCase());
  try {
    const payload = await fetchJson(`${CTGOV}?${params}`);
    let items = (payload.studies ?? []).map(normalizeStudy);
    if (country) {
      items = items.filter((item: any) =>
        item.countries.some((value: string) => value.toLowerCase().includes(country.toLowerCase())),
      );
    }
    return ok(
      { query: { condition, intervention, term, status, phase, country }, returned: items.length, items },
      "ClinicalTrials.gov API v2",
    ) as ToolResult;
  } catch (error) {
    return fail(`ClinicalTrials.gov 请求失败：${String(error)}`, { source: "clinicaltrials.gov" }) as ToolResult;
  }
}

export async function trialDetail(nctId: string): Promise<ToolResult> {
  const nct = String(nctId ?? "").trim().toUpperCase();
  if (!/^NCT\d{8}$/.test(nct)) {
    return fail("nct_id 格式应为 NCT + 8 位数字", { hint: "例如 NCT04140526" }) as ToolResult;
  }
  try {
    const study = await fetchJson(`${CTGOV}/${nct}`);
    const protocol = study.protocolSection ?? {};
    const locations = protocol.contactsLocationsModule?.locations ?? [];
    const design = protocol.designModule ?? {};
    return ok(
      {
        nct_id: nct,
        title: protocol.identificationModule?.briefTitle ?? null,
        official_title: protocol.identificationModule?.officialTitle ?? null,
        status: protocol.statusModule?.overallStatus ?? null,
        sponsor: protocol.sponsorCollaboratorsModule?.leadSponsor?.name ?? null,
        phases: design.phases ?? [],
        enrollment: design.enrollmentInfo?.count ?? null,
        conditions: protocol.conditionsModule?.conditions ?? [],
        brief_summary: String(protocol.descriptionModule?.briefSummary ?? "").slice(0, 1200),
        eligibility: String(protocol.eligibilityModule?.eligibilityCriteria ?? "").slice(0, 800),
        sex: protocol.eligibilityModule?.sex ?? null,
        min_age: protocol.eligibilityModule?.minimumAge ?? null,
        max_age: protocol.eligibilityModule?.maximumAge ?? null,
        countries: [...new Set(locations.map((item: any) => item?.country).filter(Boolean))],
        sites: locations.length,
      },
      "ClinicalTrials.gov API v2",
    ) as ToolResult;
  } catch (error) {
    return fail(`ClinicalTrials.gov 请求失败：${String(error)}`, { source: "clinicaltrials.gov" }) as ToolResult;
  }
}

export async function trialLandscape(condition: string, intervention: string | null, maxStudies = 300): Promise<ToolResult> {
  const text = String(condition ?? "").trim();
  if (!text) return fail("condition 不能为空", { hint: "例如 melanoma" }) as ToolResult;
  const maximum = clampInt(maxStudies, 300, 20, 1000);
  let token: string | undefined;
  const studies: any[] = [];
  try {
    while (studies.length < maximum) {
      const params = new URLSearchParams({
        "query.cond": text, pageSize: "200", fields: STUDY_FIELDS,
      });
      if (intervention) params.set("query.intr", intervention);
      if (token) params.set("pageToken", token);
      const payload = await fetchJson(`${CTGOV}?${params}`);
      studies.push(...(payload.studies ?? []));
      token = payload.nextPageToken;
      if (!token) break;
    }
  } catch (error) {
    if (!studies.length) {
      return fail(`ClinicalTrials.gov 请求失败：${String(error)}`, { source: "clinicaltrials.gov" }) as ToolResult;
    }
  }
  const items = studies.slice(0, maximum).map(normalizeStudy);
  const phases = items.flatMap((item: any) => item.phases?.length ? item.phases : ["NA"]);
  const years = items.map((item: any) => String(item.start_date ?? "").slice(0, 4)).filter(Boolean);
  const recent = [...items].sort((a: any, b: any) =>
    String(b.start_date ?? "").localeCompare(String(a.start_date ?? "")),
  ).slice(0, 10);
  return ok(
    {
      condition: text,
      intervention,
      total_scanned: items.length,
      by_phase: topCounts(phases, 10),
      by_status: topCounts(items.map((item: any) => item.status), 10),
      by_start_year: topCounts(years, 12).sort((a, b) => a.key.localeCompare(b.key)),
      top_sponsors: topCounts(items.map((item: any) => item.sponsor), 10),
      top_countries: topCounts(items.flatMap((item: any) => item.countries), 10),
      recent_trials: recent,
    },
    "ClinicalTrials.gov API v2",
    [`基于最多 ${maximum} 条试验的聚合，非全库。`],
  ) as ToolResult;
}

export async function drugApprovals(query: string, limit = 5): Promise<ToolResult> {
  const text = String(query ?? "").trim();
  if (!text) return fail("query 不能为空", { hint: "例如 Keytruda 或 pembrolizumab" }) as ToolResult;
  const safe = text.replace(/["\\]/g, "");
  const params = new URLSearchParams({
    search: `openfda.brand_name:"${safe}" OR openfda.generic_name:"${safe}"`,
    limit: String(clampInt(limit, 5, 1, 20)),
  });
  try {
    const payload = await fetchJson(`${OPENFDA}/drug/drugsfda.json?${params}`);
    const items = (payload.results ?? []).map((row: any) => {
      const latest = [...(row.submissions ?? [])].sort((a: any, b: any) =>
        String(b.submission_status_date ?? "").localeCompare(String(a.submission_status_date ?? "")),
      )[0] ?? {};
      return {
        application_number: row.application_number,
        sponsor: row.sponsor_name,
        brand_names: (row.openfda?.brand_name ?? []).slice(0, 5),
        generic_names: (row.openfda?.generic_name ?? []).slice(0, 5),
        products: (row.products ?? []).slice(0, 5).map((product: any) => ({
          brand: product.brand_name, dosage: product.dosage_form,
          route: product.route, marketing_status: product.marketing_status,
        })),
        latest_submission: {
          type: latest.submission_type, status: latest.submission_status, date: latest.submission_status_date,
        },
      };
    });
    return ok(
      { query: text, returned: items.length, items, last_updated: payload.meta?.last_updated ?? null },
      "openFDA drugsfda",
    ) as ToolResult;
  } catch (error) {
    return fail(`openFDA 请求失败：${String(error)}`, { source: "api.fda.gov" }) as ToolResult;
  }
}

export async function safetyRecalls(query: string, limit = 5): Promise<ToolResult> {
  const text = String(query ?? "").trim();
  if (!text) return fail("query 不能为空", { hint: "例如 losartan" }) as ToolResult;
  const safe = text.replace(/["\\]/g, "");
  const params = new URLSearchParams({
    search: `product_description:"${safe}"`,
    limit: String(clampInt(limit, 5, 1, 20)),
  });
  try {
    const payload = await fetchJson(`${OPENFDA}/drug/enforcement.json?${params}`);
    const items = (payload.results ?? []).map((row: any) => ({
      recall_number: row.recall_number,
      recalling_firm: row.recalling_firm,
      product_description: String(row.product_description ?? "").slice(0, 200),
      reason: String(row.reason_for_recall ?? "").slice(0, 200),
      classification: row.classification,
      status: row.status,
      initiated: row.recall_initiation_date,
      reported: row.report_date,
    }));
    return ok({ query: text, returned: items.length, items }, "openFDA enforcement") as ToolResult;
  } catch (error) {
    return fail(`openFDA 请求失败：${String(error)}`, { source: "api.fda.gov" }) as ToolResult;
  }
}

export async function literatureSearch(term: string, limit = 5, sort = "relevance"): Promise<ToolResult> {
  const text = String(term ?? "").trim();
  if (!text) return fail("term 不能为空", { hint: "例如 pembrolizumab resistance" }) as ToolResult;
  const max = clampInt(limit, 5, 1, 20);
  try {
    const searchParams = new URLSearchParams({
      db: "pubmed", term: text, retmax: String(max), retmode: "json", sort,
    });
    const ids = await fetchJson(`${EUTILS}/esearch.fcgi?${searchParams}`);
    const uids: string[] = ids.esearchresult?.idlist ?? [];
    if (!uids.length) return ok({ term: text, count: 0, items: [] }, "PubMed E-utilities") as ToolResult;
    const summaryParams = new URLSearchParams({ db: "pubmed", id: uids.join(","), retmode: "json" });
    const summary = await fetchJson(`${EUTILS}/esummary.fcgi?${summaryParams}`);
    const result = summary.result ?? {};
    const items = uids.map((uid) => {
      const row = result[uid] ?? {};
      return {
        pmid: uid,
        title: row.title ?? null,
        journal: row.fulljournalname ?? row.source ?? null,
        pubdate: row.pubdate ?? null,
        authors: (row.authors ?? []).slice(0, 5).map((author: any) => author.name),
        url: `https://pubmed.ncbi.nlm.nih.gov/${uid}/`,
      };
    });
    return ok(
      { term: text, total_hits: ids.esearchresult?.count ?? null, items },
      "PubMed E-utilities",
    ) as ToolResult;
  } catch (error) {
    return fail(`PubMed 请求失败：${String(error)}`, { source: "eutils.ncbi.nlm.nih.gov" }) as ToolResult;
  }
}
