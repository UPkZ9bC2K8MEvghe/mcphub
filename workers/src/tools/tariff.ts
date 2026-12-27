import seedRows from "../../data/cn_hs_seed.json";
import type { ToolResult } from "../types";
import { tradeStats } from "../comtrade";
import { cleanHtml, clampInt, digitsOnly, fail, fetchText, ok } from "../util";

const BASE = "https://www.365area.com";
const seed = seedRows as any[];

function parseDetail(html: string): Record<string, unknown> {
  const rows: Record<string, string> = {};
  const rowRe = /<tr>\s*<td[^>]*>\s*([^<]+?)\s*<\/td>\s*<td[^>]*>([\s\S]*?)<\/td>\s*<\/tr>/gi;
  for (const match of html.matchAll(rowRe)) {
    const label = cleanHtml(match[1]);
    if (label && !(label in rows)) rows[label] = cleanHtml(match[2]);
  }
  if (!rows["商品编码"]) return {};
  const chapter = html.match(/章节归属：[\s\S]*?>([^<]*第[^<]*章[^<]*)</);
  const section = html.match(/归属分类：[\s\S]*?>([^<]*类[^<]*)</);
  const supervision = html.match(/海关监管条件&nbsp;「([^」]*)」/);
  const quarantine = html.match(/HS法定检验检疫&nbsp;「([^」]*)」/);
  const recommend = html.match(/推荐查询:\s*(\d+)/);
  return {
    code: rows["商品编码"].replace(/\./g, ""),
    code_formatted: rows["商品编码"],
    name: rows["商品名称"] ?? "",
    description: rows["商品描述"] ?? "",
    english_name: rows["英文名称"] ?? "",
    declaration_elements: rows["申报要素"] ?? "",
    unit_1: rows["法定第一单位"] ?? "",
    unit_2: rows["法定第二单位"] ?? "",
    mfn_rate_raw: rows["最惠国(%)"] ?? "",
    general_rate_raw: rows["进口普通(%)"] ?? "",
    export_rate_raw: rows["出口从价关税率"] ?? "",
    vat_rate_raw: rows["增值税率"] ?? "",
    rebate_rate_raw: rows["退税率(%)"] ?? "",
    consumption_tax_raw: rows["消费税率"] ?? "",
    supervision_conditions: supervision?.[1]?.trim() ?? "",
    quarantine_conditions: quarantine?.[1]?.trim() ?? "",
    chapter: chapter ? cleanHtml(chapter[1]) : "",
    section: section ? cleanHtml(section[1]) : "",
    deprecated: html.includes("已作废"),
    recommended_code: recommend?.[1] ?? null,
  };
}

function parseSearch(html: string): any[] {
  const output: any[] = [];
  const first = /<td data-title="HS编码"><a href="[^"]*\/detail\/(\d+)"><b>([^<]+)<\/b><\/a>([\s\S]*?)<\/td>\s*<td data-title="品名">([\s\S]*?)<\/td>/gi;
  for (const match of html.matchAll(first)) {
    const english = match[4].match(/\[([^\]]+)\]/);
    output.push({
      code: match[1],
      code_formatted: cleanHtml(match[2]),
      name: cleanHtml(match[4].replace(/<br\s*\/?>[\s\S]*/i, "")),
      english_name: english ? cleanHtml(english[1]) : "",
      deprecated: match[3].includes("已作废"),
      url: `${BASE}/hscode/detail/${match[1]}`,
    });
  }
  if (output.length) return output;
  const second = /<a href="[^"]*\/detail\/(\d+)"><b>([^<]+)<\/b><\/a>\s*<\/td>\s*<td>([\s\S]*?)<\/td>/gi;
  for (const match of html.matchAll(second)) {
    const english = match[3].match(/\[([^\]]+)\]/);
    output.push({
      code: match[1],
      code_formatted: cleanHtml(match[2]),
      name: cleanHtml(match[3].replace(/<br\s*\/?>[\s\S]*/i, "")).split("[")[0].trim(),
      english_name: english ? cleanHtml(english[1]) : "",
      deprecated: html.includes("已作废"),
      url: `${BASE}/hscode/detail/${match[1]}`,
    });
  }
  return output;
}

function rate(raw: unknown): number | null {
  const text = String(raw ?? "").trim().replace(/%/g, "");
  if (!text || ["-", "—", "无"].includes(text)) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value / 100 : null;
}

export async function hsDetail(codeInput: string): Promise<ToolResult> {
  const code = digitsOnly(codeInput);
  if (code.length < 6 || code.length > 10) {
    return fail("HS 编码应为 6–10 位数字", { hint: "例如 8517130000（智能手机）" }) as ToolResult;
  }
  const warnings: string[] = [];
  let row: any = {};
  try {
    const response = await fetchText(`${BASE}/hscode/detail/${code}`);
    if (response.status === 200) row = parseDetail(response.text);
    else warnings.push(`在线查询返回 HTTP ${response.status}，使用本地种子数据。`);
  } catch (error) {
    warnings.push(`在线查询失败（${String(error)}），使用本地种子数据。`);
  }
  if (!row.code) row = seed.find((item) => item.code === code) ?? {};
  if (!row.code) {
    return fail(`未找到编码 ${code}`, {
      source: "365area / 本地种子",
      hint: "可先用 search_hs('关键词') 找到准确编码。",
    }) as ToolResult;
  }
  if (row.deprecated) warnings.push(`该编码已作废，建议改用 ${row.recommended_code ?? "上级编码"}。`);
  return ok(
    row,
    "365area.com（第三方整理，官方以海关总署/税则委为准）",
    warnings.length ? warnings : undefined,
  ) as ToolResult;
}

export async function searchHs(query: string, limit = 10): Promise<ToolResult> {
  const text = String(query ?? "").trim();
  if (!text) return fail("query 不能为空", { hint: "例如：智能手机、锂离子蓄电池、8471" }) as ToolResult;
  const max = clampInt(limit, 10, 1, 50);
  const warnings: string[] = [];
  let results: any[] = [];
  try {
    const response = await fetchText(`${BASE}/hscode/key/${encodeURIComponent(text)}`, {
      headers: { referer: `${BASE}/hscode/` },
    });
    if (response.status === 200) results = parseSearch(response.text);
  } catch (error) {
    warnings.push(`在线搜索失败（${String(error)}），使用本地种子数据。`);
  }
  const lowered = text.toLowerCase();
  const codes = new Set(results.map((row) => row.code));
  const seedHits = seed
    .filter((row) => !codes.has(row.code))
    .filter((row) =>
      String(row.name ?? "").toLowerCase().includes(lowered)
      || String(row.english_name ?? "").toLowerCase().includes(lowered)
      || String(row.code ?? "").includes(lowered),
    )
    .map((row) => ({
      code: row.code,
      code_formatted: row.code_formatted ?? row.code,
      name: row.name ?? "",
      english_name: row.english_name ?? "",
      deprecated: Boolean(row.deprecated),
      url: `${BASE}/hscode/detail/${row.code}`,
    }));
  results = [...seedHits, ...results].slice(0, max);
  return ok(
    { query: text, returned: results.length, items: results },
    "365area.com HS 查询（第三方）",
    warnings.length ? warnings : undefined,
  ) as ToolResult;
}

export async function cnDutyCalc(
  code: string,
  amount: number,
  mode = "import",
  quantity: number | null = null,
  rateType = "mfn",
): Promise<ToolResult> {
  if (amount <= 0) return fail("amount 必须为正数") as ToolResult;
  const detail = await hsDetail(code);
  if (!detail.ok) return detail;
  const row = detail.data as any;
  const warnings = [...(detail.warnings ?? [])];
  const mfn = rate(row.mfn_rate_raw);
  const general = rate(row.general_rate_raw);
  const vat = rate(row.vat_rate_raw);
  const rebate = rate(row.rebate_rate_raw);
  if (mode === "export") {
    if (rebate === null) return fail("该编码没有可用的出口退税率", { source: detail.source }) as ToolResult;
    const rebateAmount = Number((amount * rebate).toFixed(2));
    return ok(
      {
        code: row.code,
        name: row.name,
        mode,
        fob_cny: amount,
        rebate_rate: rebate,
        rebate_amount: rebateAmount,
        net_cost_cny: Number((amount - rebateAmount).toFixed(2)),
      },
      detail.source ?? "365area",
      warnings,
    ) as ToolResult;
  }
  const applied = rateType === "general" ? general : mfn;
  if (applied === null) return fail("该编码缺少可用的从价税率", { source: detail.source }) as ToolResult;
  const duty = amount * applied;
  let consumptionTax = 0;
  const rawConsumption = String(row.consumption_tax_raw ?? "");
  const pct = rate(rawConsumption);
  if (rawConsumption && pct === null) {
    const specific = rawConsumption.match(/([0-9.]+)\s*元/);
    if (specific && quantity) consumptionTax = Number(specific[1]) * quantity;
    else if (specific) warnings.push(`消费税为从量税（${rawConsumption}），需传 quantity 才能计算。`);
  } else if (pct) {
    consumptionTax = (amount + duty) * pct / (1 - pct);
  }
  const vatRate = vat ?? 0.13;
  if (vat === null) warnings.push("未取到增值税率，按 13% 估算。");
  const vatAmount = (amount + duty + consumptionTax) * vatRate;
  const totalTax = duty + consumptionTax + vatAmount;
  return ok(
    {
      code: row.code,
      name: row.name,
      mode: "import",
      rate_type: rateType,
      cif_cny: amount,
      duty_rate: applied,
      duty_cny: Number(duty.toFixed(2)),
      consumption_tax_cny: Number(consumptionTax.toFixed(2)),
      vat_rate: vatRate,
      vat_cny: Number(vatAmount.toFixed(2)),
      total_tax_cny: Number(totalTax.toFixed(2)),
      landed_cost_cny: Number((amount + totalTax).toFixed(2)),
    },
    detail.source ?? "365area",
    warnings.length ? warnings : undefined,
  ) as ToolResult;
}

export async function cnTradeStats(
  hsCode: string,
  reporter = "CHN",
  partner = "WLD",
  period = "2024",
  flow = "X",
): Promise<ToolResult> {
  return tradeStats(hsCode, reporter, partner, period, flow);
}
