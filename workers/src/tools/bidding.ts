import type { ToolResult } from "../types";
import { clampInt, cleanHtml, fail, fetchText, ok, topCounts } from "../util";

const CCGP = "http://www.ccgp.gov.cn";
const SCOPES: Record<string, string> = { zygg: "中央公告", dfgg: "地方公告" };
const CATEGORIES: Record<string, string> = {
  gkzb: "公开招标", zbgg: "中标公告", xjgg: "询价公告", gzgg: "更正公告",
};
type Bid = {
  title: string; url: string; publish_time: string; region: string; buyer: string;
  category: string; category_code: string; scope: string; source: string;
};

function parseList(html: string, scope: string, category: string): Bid[] {
  const items: Bid[] = [];
  const re = /<li>\s*<a href="(\.\/\d{6}\/t\d+_\d+\.htm)"[^>]*title="([^"]*)"[^>]*>[\s\S]*?<\/a>\s*发布时间：<em>([^<]*)<\/em>\s*地域：<em>([^<]*)<\/em>\s*采购人：<em>([^<]*)<\/em>/gi;
  for (const match of html.matchAll(re)) {
    items.push({
      title: cleanHtml(match[2]),
      url: new URL(match[1], `${CCGP}/cggg/${scope}/${category}/`).toString(),
      publish_time: match[3].trim(),
      region: match[4].trim(),
      buyer: match[5].trim(),
      category: CATEGORIES[category] ?? category,
      category_code: category,
      scope: SCOPES[scope] ?? scope,
      source: "中国政府采购网",
    });
  }
  return items;
}

async function recent(
  scopes: string[],
  categories: string[],
  pages: number,
  opts: { keyword?: string | null; region?: string | null; buyer?: string | null; days?: number | null },
): Promise<{ items: Bid[]; errors: string[]; scanned: number }> {
  const items: Bid[] = [];
  const errors: string[] = [];
  const seen = new Set<string>();
  let scanned = 0;
  let requests = 0;
  const cutoff = opts.days ? Date.now() - opts.days * 86400_000 : null;
  const keyword = String(opts.keyword ?? "").trim().toLowerCase();
  outer:
  for (const scope of scopes) {
    for (const category of categories) {
      for (let page = 0; page < pages; page++) {
        if (++requests > 20) break outer;
        const path = page === 0
          ? `${CCGP}/cggg/${scope}/${category}/`
          : `${CCGP}/cggg/${scope}/${category}/index_${page}.htm`;
        try {
          const response = await fetchText(path, {}, 15000);
          if (response.status !== 200) throw new Error(`HTTP ${response.status}`);
          for (const item of parseList(response.text, scope, category)) {
            scanned++;
            if (seen.has(item.url)) continue;
            if (keyword && !`${item.title} ${item.buyer}`.toLowerCase().includes(keyword)) continue;
            if (opts.region && !item.region.includes(opts.region)) continue;
            if (opts.buyer && !item.buyer.includes(opts.buyer)) continue;
            if (cutoff) {
              const timestamp = Date.parse(`${item.publish_time.slice(0, 10)}T00:00:00+08:00`);
              if (Number.isFinite(timestamp) && timestamp < cutoff) continue;
            }
            seen.add(item.url);
            items.push(item);
          }
        } catch (error) {
          errors.push(`${scope}/${category} p${page}: ${String(error).slice(0, 100)}`);
        }
      }
    }
  }
  return { items, errors, scanned };
}

export async function searchBids(
  keyword: string | null,
  region: string | null,
  buyer: string | null,
  category = "all",
  scope = "all",
  pages = 2,
  days: number | null = null,
  limit = 20,
): Promise<ToolResult> {
  const scopes = scope === "all" ? Object.keys(SCOPES) : Object.keys(SCOPES).filter((key) => key === scope);
  const categories = category === "all"
    ? Object.keys(CATEGORIES) : Object.keys(CATEGORIES).filter((key) => key === category);
  if (!scopes.length || !categories.length) {
    return fail("scope 或 category 参数不合法", { hint: "scope: all|zygg|dfgg; category: all|gkzb|zbgg|xjgg|gzgg" }) as ToolResult;
  }
  const result = await recent(scopes, categories, clampInt(pages, 2, 1, 10), { keyword, region, buyer, days });
  result.items.sort((a, b) => b.publish_time.localeCompare(a.publish_time));
  const warnings = ["仅扫描最近列表页，非全量；免费 Worker 单次最多抓取 20 个列表页。"];
  if (result.errors.length) warnings.push(`部分列表抓取失败：${result.errors.slice(0, 3).join("; ")}`);
  const items = result.items.slice(0, clampInt(limit, 20, 1, 100));
  return ok(
    { matched: result.items.length, returned: items.length, items },
    "中国政府采购网 ccgp.gov.cn（公开公告列表页）",
    warnings,
  ) as ToolResult;
}

export async function bidDetail(url: string): Promise<ToolResult> {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return fail("公告 URL 不合法") as ToolResult;
  }
  if (!parsed.hostname.toLowerCase().endsWith("ccgp.gov.cn")) {
    return fail("只允许 ccgp.gov.cn 域名下的公告链接", { hint: `收到：${url}` }) as ToolResult;
  }
  try {
    const response = await fetchText(url, {}, 20000);
    if (response.status !== 200) return fail(`抓取详情 HTTP ${response.status}`, { source: "中国政府采购网" }) as ToolResult;
    const html = response.text;
    const titleMatch = html.match(/<title>([\s\S]*?)<\/title>/i);
    const title = titleMatch ? cleanHtml(titleMatch[1]).replace("_中国政府采购网", "") : "";
    const labels: Record<string, string> = {
      采购项目名称: "project_name", 品目: "category", 采购单位: "buyer", 行政区域: "region",
      公告时间: "publish_time", 总中标金额: "award_amount", 项目联系人: "contact",
      项目联系电话: "phone", 采购单位地址: "buyer_address", 代理机构名称: "agency",
      代理机构地址: "agency_address", 代理机构联系方式: "agency_contact",
    };
    const fields: Record<string, string> = {};
    const rowRe = /<td[^>]*class=['"]title['"][^>]*>\s*([^<]+?)\s*<\/td>\s*<td[^>]*>([\s\S]*?)<\/td>/gi;
    for (const match of html.matchAll(rowRe)) {
      const key = labels[cleanHtml(match[1])];
      if (key && !(key in fields)) fields[key] = cleanHtml(match[2]);
    }
    const body = cleanHtml(html);
    const suppliers = [...body.matchAll(/供应商名称[：:]\s*([^\s，,。;；]+)/g)].map((match) => match[1]);
    const awards = [...body.matchAll(/中标（成交）金额[：:]\s*([0-9.,]+\s*[（(]?[万亿]?元[)）]?)/g)].map((match) => match[1]);
    const project = body.match(/项目编号[：:]\s*([A-Za-z0-9\-_/（）()]+)/);
    return ok(
      {
        title, url, ...fields,
        suppliers: [...new Set(suppliers)].slice(0, 5),
        award_amounts: awards.slice(0, 5),
        project_no: project?.[1] ?? null,
        body_excerpt: body.slice(0, 1500),
      },
      "中国政府采购网 ccgp.gov.cn 公告详情页",
    ) as ToolResult;
  } catch (error) {
    return fail(`抓取详情失败：${String(error)}`, { source: "中国政府采购网" }) as ToolResult;
  }
}

export async function bidStats(
  keyword: string | null,
  category = "all",
  scope = "all",
  pages = 3,
): Promise<ToolResult> {
  const scopes = scope === "all" ? Object.keys(SCOPES) : Object.keys(SCOPES).filter((key) => key === scope);
  const categories = category === "all"
    ? Object.keys(CATEGORIES) : Object.keys(CATEGORIES).filter((key) => key === category);
  const result = await recent(scopes, categories, clampInt(pages, 3, 1, 10), { keyword });
  return ok(
    {
      total: result.items.length,
      by_date: topCounts(result.items.map((item) => item.publish_time), 10),
      by_region: topCounts(result.items.map((item) => item.region), 10),
      by_buyer: topCounts(result.items.map((item) => item.buyer), 10),
      by_category: topCounts(result.items.map((item) => item.category_code), 10),
    },
    "中国政府采购网 ccgp.gov.cn（公开公告）",
    ["统计基于扫描到的最近列表页，非全量；免费 Worker 单次最多抓取 20 个列表页。"],
  ) as ToolResult;
}

export async function competitorProfile(
  company: string,
  scope = "all",
  pages = 1,
  maxDetails = 30,
): Promise<ToolResult> {
  const name = String(company ?? "").trim();
  if (name.length < 2) return fail("company 至少 2 个字", { hint: "例如：广州市锐步生物科技有限公司" }) as ToolResult;
  const scopes = scope === "all" ? Object.keys(SCOPES) : Object.keys(SCOPES).filter((key) => key === scope);
  const result = await recent(scopes, ["zbgg"], clampInt(pages, 1, 1, 3), {});
  const checked = result.items.slice(0, Math.min(clampInt(maxDetails, 30, 1, 30), 12));
  const hits = [];
  for (const item of checked) {
    const detail = await bidDetail(item.url);
    if (!detail.ok) continue;
    if (JSON.stringify(detail.data).includes(name)) {
      hits.push({
        title: item.title, url: item.url, publish_time: item.publish_time,
        region: item.region, buyer: item.buyer,
        award_amount: (detail.data as any).award_amount ?? null,
      });
    }
  }
  return ok(
    { company: name, checked_details: checked.length, hits },
    "中国政府采购网 ccgp.gov.cn 中标公告详情",
    ["只检查最近列表页内的部分中标公告，非全量；免费 Worker 单次最多检查 12 条详情。"],
  ) as ToolResult;
}
