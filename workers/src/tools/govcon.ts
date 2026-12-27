import type { Env, ToolResult } from "../types";
import { clampInt, cleanHtml, dateOnly, fail, fetchJson, fetchText, ok } from "../util";

const USASPENDING = "https://api.usaspending.gov/api/v2";
const CONTRACT_TYPES = ["A", "B", "C", "D"];
const GRANT_TYPES = ["02", "03", "04", "05"];
const AWARD_FIELDS = [
  "Award ID", "Recipient Name", "Award Amount", "Start Date", "End Date",
  "Awarding Agency", "Awarding Sub Agency", "Description", "Contract Award Type",
];

function dates(startDate?: string | null, endDate?: string | null) {
  return {
    start: startDate || dateOnly(-365),
    end: endDate || dateOnly(0),
  };
}

function filters(
  keyword: string | null | undefined,
  agency: string | null | undefined,
  naics: string | null | undefined,
  start: string,
  end: string,
  awardTypes: string,
) {
  const output: Record<string, unknown> = {
    award_type_codes: awardTypes === "grants" ? GRANT_TYPES : CONTRACT_TYPES,
    time_period: [{ start_date: start, end_date: end }],
  };
  if (keyword) output.keywords = [keyword];
  if (agency) output.agencies = [{ type: "awarding", tier: "toptier", name: agency }];
  if (naics) output.naics_codes = [naics];
  return output;
}

export async function searchAwards(
  keyword?: string | null,
  agency?: string | null,
  naics?: string | null,
  startDate?: string | null,
  endDate?: string | null,
  awardTypes = "contracts",
  limit = 10,
): Promise<ToolResult> {
  const { start, end } = dates(startDate, endDate);
  const max = clampInt(limit, 10, 1, 50);
  try {
    const payload = await fetchJson(`${USASPENDING}/search/spending_by_award/`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        filters: filters(keyword, agency, naics, start, end, awardTypes),
        fields: AWARD_FIELDS,
        page: 1,
        limit: max,
        sort: "Award Amount",
        order: "desc",
      }),
    });
    return ok(
      {
        filters: { keyword, agency, naics, start_date: start, end_date: end, award_types: awardTypes },
        returned: (payload.results ?? []).length,
        has_next: Boolean(payload.page_metadata?.hasNext),
        items: payload.results ?? [],
      },
      "USAspending.gov（api.usaspending.gov）",
    ) as ToolResult;
  } catch (error) {
    return fail(`USAspending 请求失败：${String(error)}`, { source: "api.usaspending.gov" }) as ToolResult;
  }
}

export async function awardCount(
  keyword?: string | null,
  agency?: string | null,
  naics?: string | null,
  startDate?: string | null,
  endDate?: string | null,
  awardTypes = "contracts",
): Promise<ToolResult> {
  const { start, end } = dates(startDate, endDate);
  try {
    const payload = await fetchJson(`${USASPENDING}/search/spending_by_award_count/`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        filters: filters(keyword, agency, naics, start, end, awardTypes),
      }),
    });
    return ok(
      { filters: { keyword, agency, start_date: start, end_date: end }, counts: payload.results ?? {} },
      "USAspending.gov",
    ) as ToolResult;
  } catch (error) {
    return fail(`USAspending 请求失败：${String(error)}`, { source: "api.usaspending.gov" }) as ToolResult;
  }
}

export async function topRecipients(
  keyword?: string | null,
  agency?: string | null,
  startDate?: string | null,
  endDate?: string | null,
  limit = 10,
): Promise<ToolResult> {
  const { start, end } = dates(startDate, endDate);
  try {
    const payload = await fetchJson(`${USASPENDING}/search/spending_by_category/recipient/`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        filters: filters(keyword, agency, null, start, end, "contracts"),
        category: "recipient",
        limit: clampInt(limit, 10, 1, 30),
        page: 1,
      }),
    });
    return ok(
      { filters: { keyword, agency, start_date: start, end_date: end }, items: payload.results ?? [] },
      "USAspending.gov",
    ) as ToolResult;
  } catch (error) {
    return fail(`USAspending 请求失败：${String(error)}`, { source: "api.usaspending.gov" }) as ToolResult;
  }
}

export async function agencySpending(): Promise<ToolResult> {
  try {
    const payload = await fetchJson(`${USASPENDING}/references/toptier_agencies/`);
    const rows = [...(payload.results ?? [])].sort(
      (a, b) => Number(b.budget_authority_amount ?? 0) - Number(a.budget_authority_amount ?? 0),
    );
    return ok({ count: rows.length, items: rows.slice(0, 30) }, "USAspending.gov") as ToolResult;
  } catch (error) {
    return fail(`USAspending 请求失败：${String(error)}`, { source: "api.usaspending.gov" }) as ToolResult;
  }
}

export async function searchOpportunities(
  env: Env,
  keyword: string,
  limit = 10,
  postedDays = 60,
): Promise<ToolResult> {
  if (!env.SAM_API_KEY) {
    return fail("未配置 SAM_API_KEY", {
      source: "sam.gov",
      hint: "到 https://open.gsa.gov/api/ 申请免费 API Key 后设置 Worker Secret；没有 Key 时可先用 search_awards。",
    }) as ToolResult;
  }
  const date = (offset: number) => {
    const value = new Date(Date.now() + offset * 86400_000);
    return `${String(value.getUTCMonth() + 1).padStart(2, "0")}/${String(value.getUTCDate()).padStart(2, "0")}/${value.getUTCFullYear()}`;
  };
  const params = new URLSearchParams({
    api_key: env.SAM_API_KEY,
    keyword,
    limit: String(clampInt(limit, 10, 1, 50)),
    postedFrom: date(-clampInt(postedDays, 60, 1, 365)),
    postedTo: date(0),
  });
  try {
    const payload = await fetchJson(`https://api.sam.gov/opportunities/v2/search?${params}`);
    return ok(
      { keyword, returned: (payload.opportunitiesData ?? []).length, items: payload.opportunitiesData ?? [] },
      "SAM.gov Opportunities API",
    ) as ToolResult;
  } catch (error) {
    return fail(`SAM.gov 请求失败：${String(error)}`, { source: "sam.gov" }) as ToolResult;
  }
}

function tag(xml: string, tagName: string): string {
  const match = xml.match(new RegExp(`<${tagName}[^>]*>([\\s\\S]*?)<\\/${tagName}>`, "i"));
  return match ? cleanHtml(match[1].replace(/<!\[CDATA\[|\]\]>/g, "")) : "";
}

export async function fpdsSearch(keyword: string, limit = 10): Promise<ToolResult> {
  const max = clampInt(limit, 10, 1, 30);
  const params = new URLSearchParams({ FEEDNAME: "PUBLIC", q: keyword, start: "0" });
  try {
    const response = await fetchText(`https://www.fpds.gov/ezsearch/FEEDS/ATOM?${params}`);
    if (response.status !== 200) {
      return fail(`FPDS HTTP ${response.status}`, { source: "fpds.gov" }) as ToolResult;
    }
    const items = [];
    for (const match of response.text.matchAll(/<entry>([\s\S]*?)<\/entry>/gi)) {
      const entry = match[1];
      const link = entry.match(/<link[^>]*href="([^"]+)"/i);
      const agency = entry.match(/<ns1:agencyID[^>]*name="([^"]*)"/i);
      items.push({
        title: tag(entry, "title"),
        url: link?.[1]?.replace(/&amp;/g, "&") ?? "",
        modified: tag(entry, "modified"),
        piid: tag(entry, "ns1:PIID"),
        agency: agency ? cleanHtml(agency[1]) : "",
        obligated_amount: tag(entry, "ns1:obligatedAmount"),
        description: tag(entry, "ns1:descriptionOfContractRequirement").slice(0, 200),
      });
      if (items.length >= max) break;
    }
    return ok({ keyword, returned: items.length, items }, "FPDS-NG ATOM feed") as ToolResult;
  } catch (error) {
    return fail(`FPDS 请求失败：${String(error)}`, { source: "fpds.gov" }) as ToolResult;
  }
}
