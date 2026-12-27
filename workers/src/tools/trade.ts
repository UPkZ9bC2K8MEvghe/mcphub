import additionalDutyRows from "../../data/us_additional_duties.json";
import type { Env, ToolResult } from "../types";
import { tradeStats } from "../comtrade";
import { clampInt, digitsOnly, fail, ok } from "../util";

const ORIGINS: Record<string, string> = {
  CN: "China", CHN: "China", 中国: "China",
  US: "United States", USA: "United States", 美国: "United States",
  VN: "Vietnam", 越南: "Vietnam", IN: "India", 印度: "India",
  MX: "Mexico", 墨西哥: "Mexico", CA: "Canada", 加拿大: "Canada",
  DE: "Germany", 德国: "Germany", JP: "Japan", 日本: "Japan",
  KR: "Korea, South", 韩国: "Korea, South", TW: "Taiwan", 台湾: "Taiwan",
  TH: "Thailand", 泰国: "Thailand", MY: "Malaysia", 马来西亚: "Malaysia",
  ID: "Indonesia", 印尼: "Indonesia", BR: "Brazil", 巴西: "Brazil",
  TR: "Turkey", 土耳其: "Turkey", GB: "United Kingdom", 英国: "United Kingdom",
};

const MPF_RATE = 0.003464;
const MPF_MIN = 32.71;
const MPF_MAX = 634.61;
const HMF_RATE = 0.00125;

type HtsRow = {
  code: string;
  digits: string;
  description: string | null;
  full_description: string | null;
  general_rate: string | null;
};

function originName(origin: string): string {
  const raw = String(origin ?? "").trim();
  return ORIGINS[raw] ?? ORIGINS[raw.toUpperCase()] ?? raw;
}

function fmtRate(raw: unknown): number | null {
  const text = String(raw ?? "").trim();
  if (!text) return null;
  if (["free", "none"].includes(text.toLowerCase())) return text.toLowerCase() === "free" ? 0 : null;
  const match = text.match(/([0-9.]+)\s*%/);
  return match ? Number(match[1]) / 100 : null;
}

function cleanRow(row: HtsRow) {
  return {
    code: row.code,
    digits: row.digits,
    description: row.description ?? "",
    full_description: row.full_description ?? "",
    general_rate: row.general_rate ?? "",
  };
}

export async function htsLookup(env: Env, query: string, limit = 10): Promise<ToolResult> {
  const text = String(query ?? "").trim();
  if (!text) return fail("query 不能为空", { hint: "例如 85076000 或 lithium battery" }) as ToolResult;
  const max = clampInt(limit, 10, 1, 50);
  const digits = digitsOnly(text);
  let rows: HtsRow[] = [];
  if (digits.length >= 4) {
    const result = await env.DB.prepare(
      "SELECT code,digits,description,full_description,general_rate FROM hts WHERE digits LIKE ? ORDER BY level,digits LIMIT ?",
    ).bind(`${digits}%`, Math.min(max * 3, 150)).all<HtsRow>();
    rows = result.results ?? [];
  }
  if (!rows.length) {
    const tokens = text.toLowerCase().split(/\s+/).filter(Boolean).map((token) => token.replace(/["']/g, ""));
    if (tokens.length) {
      const match = tokens.map((token) => `"${token.replace(/"/g, "")}"`).join(" AND ");
      try {
        const result = await env.DB.prepare(
          "SELECT h.code,h.digits,h.description,h.full_description,h.general_rate FROM hts_fts JOIN hts h ON h.rowid=hts_fts.rowid WHERE hts_fts MATCH ? ORDER BY h.level,h.digits LIMIT ?",
        ).bind(match, Math.min(max * 4, 200)).all<HtsRow>();
        rows = result.results ?? [];
      } catch {
        const like = `%${text.slice(0, 60)}%`;
        const result = await env.DB.prepare(
          "SELECT code,digits,description,full_description,general_rate FROM hts WHERE lower(description) LIKE lower(?) OR lower(full_description) LIKE lower(?) ORDER BY level,digits LIMIT ?",
        ).bind(like, like, max).all<HtsRow>();
        rows = result.results ?? [];
      }
    }
  }
  rows.sort((a, b) => Number(a.digits) - Number(b.digits) || a.digits.localeCompare(b.digits));
  const items = rows.slice(0, max).map(cleanRow);
  return ok(
    { query: text, returned: items.length, items },
    "USITC HTS（community mirror，已导入 Cloudflare D1）",
  ) as ToolResult;
}

export function additionalDuties(origin: string, includeEnded = false): ToolResult {
  const country = originName(origin);
  let rows = (additionalDutyRows as any[]).filter(
    (row) => String(row.country ?? "").toLowerCase() === country.toLowerCase(),
  );
  if (!includeEnded) {
    rows = rows.filter((row) => !String(row.status ?? "").toLowerCase().startsWith("ended"));
  }
  const seen = new Set<string>();
  const items = [];
  for (const row of rows) {
    if (seen.has(row.heading)) continue;
    seen.add(row.heading);
    items.push({
      heading: row.heading,
      added_percent: row.added_percent === null || row.added_percent === "" ? null : Number(row.added_percent),
      rate_text: row.rate_text ?? "",
      status: row.status ?? "",
      description: String(row.description ?? "").slice(0, 300),
    });
  }
  return ok(
    { country, count: items.length, items },
    "checkdutyrates/us-tariff-data（Chapter 99 by country）",
    ["同一条款只对特定商品/海关编码生效，不能简单相加；请按商品归类确认适用税号。"],
  ) as ToolResult;
}

export async function tradeDutyCalc(
  env: Env,
  htsCode: string,
  valueUsd: number,
  origin = "CN",
  addedPercent: number | null = null,
  includeFees = true,
): Promise<ToolResult> {
  if (!Number.isFinite(valueUsd) || valueUsd <= 0) return fail("value_usd 必须为正数") as ToolResult;
  const digits = digitsOnly(htsCode);
  if (digits.length < 8) {
    return fail("hts_code 需要 8 位", { hint: "例如 85076000；可先 hts_lookup('lithium battery')" }) as ToolResult;
  }
  let result = await env.DB.prepare(
    "SELECT code,digits,description,full_description,general_rate FROM hts WHERE digits=? LIMIT 1",
  ).bind(digits.slice(0, 8)).first<HtsRow>();
  if (!result) {
    result = await env.DB.prepare(
      "SELECT code,digits,description,full_description,general_rate FROM hts WHERE digits LIKE ? ORDER BY level LIMIT 1",
    ).bind(`${digits.slice(0, 6)}%`).first<HtsRow>();
  }
  if (!result) return fail(`未找到 HTS ${htsCode}`, { hint: "先调用 hts_lookup 确认 8 位编码" }) as ToolResult;
  const warnings: string[] = [];
  let mfn = fmtRate(result.general_rate);
  if (mfn === null) {
    warnings.push(`general_rate='${result.general_rate ?? ""}' 非纯从价税率（可能含从量税），MFN 按 0 处理。`);
    mfn = 0;
  }
  const mfnDuty = valueUsd * mfn;
  const added = addedPercent === null ? 0 : valueUsd * Number(addedPercent) / 100;
  let mpf = 0;
  let hmf = 0;
  if (includeFees) {
    mpf = Math.min(Math.max(valueUsd * MPF_RATE, MPF_MIN), MPF_MAX);
    hmf = valueUsd * HMF_RATE;
  }
  const fees = mpf + hmf;
  const total = mfnDuty + added;
  return ok(
    {
      hts_code: result.code,
      description: result.description ?? "",
      origin: originName(origin),
      value_usd: valueUsd,
      mfn_rate: mfn,
      mfn_duty_usd: Number(mfnDuty.toFixed(2)),
      added_percent: addedPercent,
      added_duty_usd: Number(added.toFixed(2)),
      mpf_usd: Number(mpf.toFixed(2)),
      hmf_usd: Number(hmf.toFixed(2)),
      total_duty_usd: Number(total.toFixed(2)),
      total_landed_usd: Number((valueUsd + total + fees).toFixed(2)),
      assumptions: [
        "MFN 取 HTS general rate；未含反倾销/反补贴税、配额、州税",
        "Chapter 99 附加税需按商品确认后用 added_percent 传入",
      ],
    },
    "USITC HTS + Chapter 99（community mirror）",
    warnings.length ? warnings : undefined,
  ) as ToolResult;
}

function normName(value: string): string {
  return String(value ?? "")
    .toUpperCase()
    .replace(/[^A-Z0-9\u4e00-\u9fff ]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function bigrams(value: string): Map<string, number> {
  const out = new Map<string, number>();
  for (let i = 0; i < value.length - 1; i++) {
    const gram = value.slice(i, i + 2);
    out.set(gram, (out.get(gram) ?? 0) + 1);
  }
  return out;
}

function scoreName(query: string, target: string): number {
  if (!query || !target) return 0;
  if (query === target) return 1;
  const qTokens = new Set(query.split(" "));
  const tTokens = new Set(target.split(" "));
  if (qTokens.size === tTokens.size && [...qTokens].every((token) => tTokens.has(token))) return 0.98;
  let overlap = 0;
  for (const token of qTokens) if (tTokens.has(token)) overlap++;
  const jaccard = overlap / Math.max(1, new Set([...qTokens, ...tTokens]).size);
  const qa = bigrams(query);
  const ta = bigrams(target);
  let common = 0;
  for (const [gram, count] of qa) common += Math.min(count, ta.get(gram) ?? 0);
  const dice = (2 * common) / Math.max(1, Math.max(1, query.length - 1) + Math.max(1, target.length - 1));
  return 0.75 * dice + 0.25 * jaccard;
}

export async function sanctionsScreen(
  env: Env,
  name: string,
  threshold = 0.82,
  limit = 10,
): Promise<ToolResult> {
  const input = String(name ?? "").trim();
  if (input.length < 2) return fail("name 至少 2 个字符") as ToolResult;
  const max = clampInt(limit, 10, 1, 50);
  const query = normName(input);
  const first = (query.split(" ")[0] ?? query).slice(0, 3);
  const prefixes = new Set<string>([first, query.slice(0, 3)]);
  const conditions = [...prefixes].filter(Boolean).map(() => "(norm >= ? AND norm < ?)").join(" OR ") || "1=0";
  const bindings: string[] = [];
  for (const prefix of prefixes) {
    if (!prefix) continue;
    bindings.push(prefix, `${prefix}\uffff`);
  }
  const candidates = await env.DB.prepare(
    `SELECT DISTINCT sid FROM sanction_terms WHERE ${conditions} LIMIT 700`,
  ).bind(...bindings).all<{ sid: number }>();
  const ids = [...new Set((candidates.results ?? []).map((row) => row.sid))];
  if (!ids.length) {
    return ok(
      { query: input, threshold, match_count: 0, matches: [] },
      "OFAC SDN + UN Security Council Consolidated List（Cloudflare D1）",
      ["结果为名称模糊匹配，需结合出生日期/地址/证件号人工复核；不构成合规结论。"],
    ) as ToolResult;
  }
  const placeholders = ids.map(() => "?").join(",");
  const sanctionRows = await env.DB.prepare(
    `SELECT seq,source,source_id,name,type,program,country,listed_on,aliases_json FROM sanctions WHERE seq IN (${placeholders})`,
  ).bind(...ids).all<any>();
  const termRows = await env.DB.prepare(
    `SELECT sid,term,is_alias FROM sanction_terms WHERE sid IN (${placeholders})`,
  ).bind(...ids).all<any>();
  const termsBySid = new Map<number, string[]>();
  for (const row of termRows.results ?? []) {
    const list = termsBySid.get(row.sid) ?? [];
    list.push(normName(row.term));
    termsBySid.set(row.sid, list);
  }
  const scored = [];
  for (const row of sanctionRows.results ?? []) {
    let score = 0;
    for (const term of termsBySid.get(row.seq) ?? [normName(row.name)]) {
      score = Math.max(score, scoreName(query, term));
    }
    if (score >= threshold) scored.push({ score, row });
  }
  scored.sort((a, b) => b.score - a.score);
  const matches = scored.slice(0, max).map(({ score, row }) => ({
    score: Number(score.toFixed(3)),
    name: row.name,
    aliases: JSON.parse(row.aliases_json || "[]").slice(0, 5),
    type: row.type,
    program: row.program,
    country: row.country,
    listed_on: row.listed_on,
    id: row.source_id,
    source: row.source,
  }));
  return ok(
    { query: input, threshold, match_count: matches.length, matches },
    "OFAC SDN + UN Security Council Consolidated List（Cloudflare D1）",
    ["结果为名称模糊匹配，需结合出生日期/地址/证件号人工复核；不构成合规结论。"],
  ) as ToolResult;
}

export async function complianceTradeStats(
  hsCode: string,
  reporter = "CHN",
  partner = "USA",
  period = "2024",
  flow = "X",
): Promise<ToolResult> {
  return tradeStats(hsCode, reporter, partner, period, flow);
}
