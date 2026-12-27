import seedData from "../../data/patent_seed.json";
import type { Env, ToolResult } from "../types";
import { clampInt, fail, fetchJson, ok } from "../util";

const seed = seedData as any[];

function tokens(value: string): string[] {
  return (String(value ?? "").match(/[A-Za-z0-9\u4e00-\u9fff]+/g) ?? [])
    .map((token) => token.toLowerCase()).filter((token) => token.length > 1);
}

export function providersStatus(env: Env): ToolResult {
  return ok(
    {
      patentsview: { configured: Boolean(env.PATENTSVIEW_API_KEY), env: "PATENTSVIEW_API_KEY" },
      uspto_odp: { configured: Boolean(env.USPTO_API_KEY), env: "USPTO_API_KEY" },
      local_index: { configured: seed.length > 0, records: seed.length, sample: true },
      active: env.USPTO_API_KEY ? "uspto_odp" : env.PATENTSVIEW_API_KEY ? "patentsview" : "local",
    },
    "mcphub configuration",
    ["无 API Key 时使用本地示例索引（sample=true），只用于验证工具链，不代表真实法律状态或全球全量数据。"],
  ) as ToolResult;
}

function localSearch(query: string | null, assignee: string | null, dateFrom: string | null, dateTo: string | null, limit: number) {
  const queryTokens = tokens(query ?? "");
  const assigneeTokens = tokens(assignee ?? "");
  const scored = [];
  for (const row of seed) {
    const blob = [row.title, row.abstract, row.assignee, ...(row.assignees ?? []), ...(row.cpc ?? [])].join(" ").toLowerCase();
    const score = queryTokens.filter((token) => blob.includes(token)).length;
    if (queryTokens.length && score === 0) continue;
    if (assigneeTokens.length && !assigneeTokens.some((token) =>
      `${row.assignee ?? ""} ${(row.assignees ?? []).join(" ")}`.toLowerCase().includes(token))) continue;
    const date = row.filing_date ?? row.grant_date ?? "";
    if (dateFrom && date && date < dateFrom) continue;
    if (dateTo && date && date > dateTo) continue;
    scored.push({ score, row });
  }
  scored.sort((a, b) => b.score - a.score || String(b.row.filing_date ?? "").localeCompare(String(a.row.filing_date ?? "")));
  return scored.slice(0, limit).map(({ row }) => ({ ...row, sample: true }));
}

async function patentsViewSearch(
  env: Env,
  query: string | null,
  assignee: string | null,
  dateFrom: string | null,
  dateTo: string | null,
  limit: number,
) {
  let q: any = query ? { _text_any: { patent_title: query } } : {};
  if (assignee) {
    const assigneeQuery = { _text_any: { assignee_organization: assignee } };
    q = Object.keys(q).length ? { _and: [q, assigneeQuery] } : assigneeQuery;
  }
  if (dateFrom || dateTo) {
    const date: any = {};
    if (dateFrom) date._gte = { patent_date: dateFrom };
    if (dateTo) date._lte = { patent_date: dateTo };
    q = Object.keys(q).length ? { _and: [q, date] } : date;
  }
  if (!Object.keys(q).length) q = { _gte: { patent_date: "2000-01-01" } };
  const params = new URLSearchParams({
    q: JSON.stringify(q),
    f: JSON.stringify(["patent_id", "patent_title", "patent_date", "patent_abstract", "assignees"]),
    o: JSON.stringify({ per_page: limit }),
  });
  const payload = await fetchJson(`https://search.patentsview.org/api/v1/patent/?${params}`, {
    headers: { "X-Api-Key": env.PATENTSVIEW_API_KEY ?? "", accept: "application/json" },
  });
  return (payload.patents ?? []).slice(0, limit).map((patent: any) => {
    const assignees = (patent.assignees ?? []).map((item: any) => item.assignee_organization).filter(Boolean);
    return {
      patent_id: patent.patent_id,
      title: patent.patent_title,
      abstract: String(patent.patent_abstract ?? "").slice(0, 600),
      assignee: assignees.join("; "),
      assignees,
      filing_date: patent.patent_date,
      grant_date: patent.patent_date,
      provider: "patentsview",
      sample: false,
    };
  });
}

async function usptoSearch(env: Env, query: string, limit: number) {
  const params = new URLSearchParams({ q: query, limit: String(limit), offset: "0" });
  const payload = await fetchJson(`https://api.uspto.gov/api/v1/patent/applications/search?${params}`, {
    headers: { "X-API-KEY": env.USPTO_API_KEY ?? "", accept: "application/json" },
  });
  const raw = payload.patentApplications ?? payload.results ?? payload.data ?? [];
  return raw.slice(0, limit).map((patent: any) => ({
    patent_id: patent.patentNumber ?? patent.applicationNumber ?? patent.id,
    title: patent.inventionTitle ?? patent.title,
    assignee: patent.applicantName ?? patent.assignee?.name ?? "",
    filing_date: patent.filingDate,
    grant_date: patent.grantDate,
    provider: "uspto_odp",
    sample: false,
  }));
}

async function search(
  env: Env,
  query: string | null,
  assignee: string | null,
  dateFrom: string | null,
  dateTo: string | null,
  limit: number,
  provider = "auto",
): Promise<{ items: any[]; used: string }> {
  let selected = provider;
  if (provider === "auto") selected = env.USPTO_API_KEY ? "uspto_odp" : env.PATENTSVIEW_API_KEY ? "patentsview" : "local";
  try {
    if (selected === "uspto_odp" && env.USPTO_API_KEY) {
      return { items: await usptoSearch(env, [query, assignee].filter(Boolean).join(" "), limit), used: selected };
    }
    if (selected === "patentsview" && env.PATENTSVIEW_API_KEY) {
      return { items: await patentsViewSearch(env, query, assignee, dateFrom, dateTo, limit), used: selected };
    }
  } catch (error) {
    if (provider !== "auto") throw error;
  }
  return { items: localSearch(query, assignee, dateFrom, dateTo, limit), used: "local" };
}

export async function patentSearch(
  env: Env,
  query: string | null,
  assignee: string | null,
  dateFrom: string | null,
  dateTo: string | null,
  limit = 10,
  provider = "auto",
): Promise<ToolResult> {
  if (!query && !assignee) return fail("query 或 assignee 至少提供一个") as ToolResult;
  const max = clampInt(limit, 10, 1, 50);
  try {
    const { items, used } = await search(env, query, assignee, dateFrom, dateTo, max, provider);
    return ok(
      { query, assignee, date_from: dateFrom, date_to: dateTo, provider: used, returned: items.length, items },
      `patent provider: ${used}`,
      used === "local" ? ["当前使用本地示例索引（sample=true）；配置 PATENTSVIEW_API_KEY 或 USPTO_API_KEY 后返回真实数据。"] : undefined,
    ) as ToolResult;
  } catch (error) {
    return fail(`专利检索失败：${String(error)}`, {
      source: provider,
      hint: "检查对应 API Key；或改用 provider='local' 验证工具链。",
    }) as ToolResult;
  }
}

export async function patentDetail(env: Env, patentId: string, provider = "auto"): Promise<ToolResult> {
  const pid = String(patentId ?? "").trim();
  if (!pid) return fail("patent_id 不能为空", { hint: "例如 US10123456B2 或 SAMPLE-0001" }) as ToolResult;
  const local = seed.find((row) => String(row.patent_id).toLowerCase() === pid.toLowerCase());
  if (local) return ok(local, "local index (sample data)") as ToolResult;
  try {
    const { items, used } = await search(env, pid, null, null, null, 5, provider);
    const exact = items.find((item) => String(item.patent_id ?? "").toLowerCase() === pid.toLowerCase()) ?? items[0];
    if (!exact) return fail(`未找到 ${pid}`, { source: used }) as ToolResult;
    return ok(exact, `patent provider: ${used}`) as ToolResult;
  } catch (error) {
    return fail(`查询失败：${String(error)}`, { source: provider }) as ToolResult;
  }
}

export function familyLookup(): ToolResult {
  return fail("同族查询需要 EPO OPS Key（当前 Cloudflare 部署未配置）", {
    source: "epo_ops",
    hint: "在 https://developers.epo.org 注册免费应用并配置 EPO_OPS_KEY / EPO_OPS_SECRET 后启用；也可在本地 Python 版使用。",
  }) as ToolResult;
}

export async function assigneeLandscape(
  env: Env,
  query: string | null,
  assignee: string | null,
  dateFrom: string | null,
  dateTo: string | null,
  limit = 20,
): Promise<ToolResult> {
  try {
    const { items, used } = await search(env, query, assignee, dateFrom, dateTo, Math.max(50, clampInt(limit, 20, 1, 50)));
    const count = (values: string[]) => {
      const map = new Map<string, number>();
      for (const value of values) if (value) map.set(value, (map.get(value) ?? 0) + 1);
      return [...map.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([key, amount]) => ({ key, count: amount }));
    };
    return ok(
      {
        query, assignee, provider: used, scanned: items.length,
        top_assignees: count(items.map((item) => String(item.assignee ?? "未标注").split(";")[0].trim())),
        by_year: count(items.map((item) => String(item.filing_date ?? item.grant_date ?? "").slice(0, 4)))
          .sort((a, b) => a.key.localeCompare(b.key)),
        top_cpc: count(items.flatMap((item) => item.cpc ?? [])),
      },
      `patent provider: ${used}`,
      [used === "local" ? "本地示例数据，仅演示聚合逻辑。" : "基于当前结果集聚合，非全库统计。"],
    ) as ToolResult;
  } catch (error) {
    return fail(`专利检索失败：${String(error)}`) as ToolResult;
  }
}

export async function ftoScreen(
  env: Env,
  productKeywords: string,
  assignee: string | null,
  limit = 20,
): Promise<ToolResult> {
  const keywords = String(productKeywords ?? "").trim();
  if (!keywords) return fail("product_keywords 不能为空", { hint: "例如 'wireless charging coil'" }) as ToolResult;
  try {
    const { items, used } = await search(env, keywords, assignee, null, null, clampInt(limit, 20, 1, 50));
    const kws = tokens(keywords);
    const candidates = items.map((item) => {
      const blob = `${item.title ?? ""} ${item.abstract ?? ""}`.toLowerCase();
      const overlap = kws.filter((keyword) => blob.includes(keyword)).length;
      const attention = overlap >= Math.max(2, kws.length) ? "高" : overlap >= 2 ? "中" : "低";
      return {
        patent_id: item.patent_id, title: item.title, assignee: item.assignee,
        date: item.filing_date ?? item.grant_date, keyword_overlap: overlap,
        attention, provider: used, sample: Boolean(item.sample),
      };
    }).sort((a, b) => b.keyword_overlap - a.keyword_overlap);
    return ok(
      { keywords, provider: used, candidates },
      `patent provider: ${used}`,
      ["FTO 初筛为关键词启发式，不能替代权利要求比对与律师意见；请对高关注专利逐篇阅读权利要求。"],
    ) as ToolResult;
  } catch (error) {
    return fail(`FTO 检索失败：${String(error)}`) as ToolResult;
  }
}
