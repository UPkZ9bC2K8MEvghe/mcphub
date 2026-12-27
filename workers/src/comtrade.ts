import partners from "../data/comtrade_partners.json";
import { fetchJson, ok, digitsOnly, clampInt } from "./util";
import type { ToolResult } from "./types";

type Partner = { id: number; iso3?: string; name?: string; is_group?: boolean };
const rows = partners as Partner[];
const byIso = new Map<string, number>();
const byId = new Map<number, Partner>();
for (const row of rows) {
  byId.set(row.id, row);
  let iso = (row.iso3 ?? "").toUpperCase();
  if (iso === "W00") iso = "WLD";
  if (!iso) continue;
  const previous = byIso.get(iso);
  if (previous === undefined) {
    byIso.set(iso, row.id);
    continue;
  }
  const previousRow = byId.get(previous);
  const currentClean = !(row.name ?? "").includes("(");
  const previousClean = !(previousRow?.name ?? "").includes("(");
  if ((currentClean && !previousClean) || (currentClean === previousClean && row.id > previous)) {
    byIso.set(iso, row.id);
  }
}

const aliases: Record<string, string> = {
  中国: "CHN", 美国: "USA", 日本: "JPN", 韩国: "KOR", 德国: "DEU", 法国: "FRA",
  英国: "GBR", 意大利: "ITA", 荷兰: "NLD", 越南: "VNM", 印度: "IND", 泰国: "THA",
  马来西亚: "MYS", 印尼: "IDN", 印度尼西亚: "IDN", 菲律宾: "PHL", 新加坡: "SGP",
  香港: "HKG", 台湾: "TWN", 俄罗斯: "RUS", 澳大利亚: "AUS", 巴西: "BRA",
  墨西哥: "MEX", 加拿大: "CAN", 沙特: "SAU", 阿联酋: "ARE", 土耳其: "TUR",
  南非: "ZAF", 波兰: "POL", 比利时: "BEL", 西班牙: "ESP", 全球: "WLD", 世界: "WLD",
  world: "WLD",
};

export function resolveCode(value: string): number | undefined {
  const raw = String(value ?? "").trim();
  if (/^\d+$/.test(raw)) return Number(raw);
  const iso = aliases[raw] ?? aliases[raw.toLowerCase()] ?? raw.toUpperCase();
  if (byIso.has(iso)) return byIso.get(iso);
  for (const row of byId.values()) {
    if ((row.name ?? "").toLowerCase() === raw.toLowerCase()) return row.id;
  }
  return undefined;
}

export function nameOf(code: number): string {
  const row = byId.get(code);
  if (!row) return String(code);
  if (row.is_group && row.name === "World") return "全球";
  return row.name ?? String(code);
}

export async function tradeStats(
  hsCode: string,
  reporter = "CHN",
  partner = "WLD",
  period = "2024",
  flow = "X",
): Promise<ToolResult> {
  const hs = digitsOnly(hsCode);
  if (hs.length < 6) return { ok: false, error: "hs_code 至少 6 位", as_of: new Date().toISOString() };
  const reporterCode = resolveCode(reporter);
  const partnerCode = resolveCode(partner);
  if (!reporterCode || !partnerCode) {
    return { ok: false, error: "reporter/partner 无法识别（可用 ISO3、中文名或 Comtrade 数字码）", as_of: new Date().toISOString() };
  }
  const flowCode = flow.toUpperCase();
  if (!["X", "M"].includes(flowCode)) {
    return { ok: false, error: "flow 只能是 X（出口）或 M（进口）", as_of: new Date().toISOString() };
  }
  const params = new URLSearchParams({
    reporterCode: String(reporterCode),
    period: String(period),
    partnerCode: String(partnerCode),
    flowCode,
    cmdCode: hs.slice(0, 6),
  });
  try {
    const payload = await fetchJson(
      `https://comtradeapi.un.org/public/v1/preview/C/A/HS?${params}`,
    );
    const items = (payload.data ?? []).map((row: any) => ({
      reporter: nameOf(row.reporterCode),
      partner: nameOf(row.partnerCode),
      flow: row.flowCode === "X" ? "出口" : "进口",
      period: row.period,
      hs6: row.cmdCode,
      trade_value_usd: row.primaryValue,
      net_weight_kg: row.netWgt,
      quantity: row.qty,
    }));
    return ok(
      { hs6: hs.slice(0, 6), reporter, partner, period: String(period), flow: flowCode, rows: items },
      "UN Comtrade public preview API",
      ["预览接口返回年度数据、HS 6 位口径；更长编码自动截取前 6 位。"],
    ) as ToolResult;
  } catch (error) {
    return { ok: false, error: `UN Comtrade 请求失败：${String(error)}`, as_of: new Date().toISOString(), source: "comtradeapi.un.org" };
  }
}

export { clampInt };
