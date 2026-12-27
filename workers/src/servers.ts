import type { Env, ToolResult } from "./types";
import { fail } from "./util";
import {
  additionalDuties, complianceTradeStats, htsLookup, sanctionsScreen, tradeDutyCalc,
} from "./tools/trade";
import { cnDutyCalc, cnTradeStats, hsDetail, searchHs } from "./tools/tariff";
import {
  agencySpending, awardCount, fpdsSearch, searchAwards, searchOpportunities, topRecipients,
} from "./tools/govcon";
import {
  drugApprovals, literatureSearch, safetyRecalls, searchTrials, trialDetail, trialLandscape,
} from "./tools/clinical";
import {
  assigneeLandscape, familyLookup, ftoScreen, patentDetail, patentSearch, providersStatus,
} from "./tools/patent";
import { bidDetail, bidStats, competitorProfile, searchBids } from "./tools/bidding";

type JsonSchema = { type: string; description?: string; items?: JsonSchema };
type ToolDef = {
  name: string;
  description: string;
  props: Record<string, JsonSchema>;
  required?: string[];
  handler: (args: any, env: Env) => Promise<ToolResult> | ToolResult;
};
export type ServerDef = {
  name: string;
  title: string;
  instructions: string;
  tools: ToolDef[];
};

const S = (description: string): JsonSchema => ({ type: "string", description });
const N = (description: string): JsonSchema => ({ type: "number", description });
const I = (description: string): JsonSchema => ({ type: "integer", description });
const B = (description: string): JsonSchema => ({ type: "boolean", description });

const trade: ServerDef = {
  name: "trade-compliance",
  title: "全球贸易合规",
  instructions: "HTS 归类、Chapter 99 附加税、美国进口关税测算、OFAC/UN 制裁名单筛查与 UN Comtrade 贸易统计。",
  tools: [
    { name: "hts_lookup", description: "按 HTS 编码前缀或英文关键词查询美国协调关税表；返回编码、描述和税率。", props: { query: S("HTS 编码或英文关键词，如 85076000 / lithium battery"), limit: I("返回条数，1-50") }, required: ["query"], handler: (a, e) => htsLookup(e, a.query, a.limit) },
    { name: "additional_duties", description: "列出某原产国适用的美国 Chapter 99 附加关税及状态；同一条款不能简单相加。", props: { origin: S("原产国 ISO2、英文名或中文名"), include_ended: B("是否包含已结束条款") }, required: ["origin"], handler: (a) => additionalDuties(a.origin, Boolean(a.include_ended)) },
    { name: "duty_calc", description: "按 HTS、货值和原产国测算美国进口 MFN 关税、附加税、MPF/HMF 与到岸成本。", props: { hts_code: S("8 位 HTS 编码"), value_usd: N("报关货值 USD"), origin: S("原产国，默认 CN"), added_percent: N("适用 Chapter 99 附加税率百分比"), include_fees: B("是否计入 MPF/HMF") }, required: ["hts_code", "value_usd"], handler: (a, e) => tradeDutyCalc(e, a.hts_code, Number(a.value_usd), a.origin ?? "CN", a.added_percent ?? null, a.include_fees ?? true) },
    { name: "sanctions_screen", description: "在 OFAC SDN 与 UN  consolidated 名单中做名称/别名模糊筛查；结果是线索，不构成合规结论。", props: { name: S("个人、公司或船舶名称"), threshold: N("匹配阈值，默认 0.82"), limit: I("返回条数，1-50") }, required: ["name"], handler: (a, e) => sanctionsScreen(e, a.name, a.threshold ?? 0.82, a.limit) },
    { name: "sanctions_refresh", description: "刷新制裁名单。Cloudflare 免费版不执行长时间刷新任务，名单由部署脚本更新到 D1。", props: {}, handler: () => fail("Cloudflare 免费版不提供在线名单刷新", { hint: "使用仓库 scripts/export_worker_data.py + wrangler d1 execute 更新；在线筛查仍读取最近一次导入的 D1 数据。" }) },
    { name: "trade_stats", description: "查询某 HS 6 位商品的年度进出口额（UN Comtrade 公共预览接口）。", props: { hs_code: S("HS 6 位编码"), reporter: S("报告国，默认 CHN"), partner: S("伙伴国，默认 USA"), period: S("年份，默认 2024"), flow: S("X 出口 / M 进口") }, required: ["hs_code"], handler: (a) => complianceTradeStats(a.hs_code, a.reporter ?? "CHN", a.partner ?? "USA", a.period ?? "2024", a.flow ?? "X") },
  ],
};

const tariff: ServerDef = {
  name: "cn-tariff",
  title: "中国 HS 与关税",
  instructions: "中国 HS 归类、税则明细、进口税费/出口退税测算和进出口贸易统计。",
  tools: [
    { name: "search_hs", description: "按中文/英文关键词或编码搜索中国 HS 编码，含本地热门种子兜底。", props: { query: S("关键词或编码，如 智能手机 / 8471"), limit: I("返回条数") }, required: ["query"], handler: (a) => searchHs(a.query, a.limit) },
    { name: "hs_detail", description: "查询中国 HS 编码的最惠国/普通税率、增值税、退税率、监管条件和申报要素。", props: { code: S("6-10 位 HS 编码") }, required: ["code"], handler: (a) => hsDetail(a.code) },
    { name: "duty_calc", description: "测算中国进口税费或出口退税；进口支持从价税与数量型消费税。", props: { code: S("HS 编码"), amount: N("人民币完税价或 FOB 金额"), mode: S("import 或 export"), quantity: N("数量"), rate_type: S("mfn 或 general") }, required: ["code", "amount"], handler: (a) => cnDutyCalc(a.code, Number(a.amount), a.mode ?? "import", a.quantity ?? null, a.rate_type ?? "mfn") },
    { name: "trade_stats", description: "查询中国或其它报告国某 HS 6 位商品的年度进出口额。", props: { hs_code: S("HS 6 位编码"), reporter: S("报告国，默认 CHN"), partner: S("伙伴国，默认 WLD"), period: S("年份"), flow: S("X 或 M") }, required: ["hs_code"], handler: (a) => cnTradeStats(a.hs_code, a.reporter ?? "CHN", a.partner ?? "WLD", a.period ?? "2024", a.flow ?? "X") },
  ],
};

const govcon: ServerDef = {
  name: "us-govcon",
  title: "美国政府合同",
  instructions: "检索 USAspending 联邦合同/拨款、头部承包商和机构支出，以及 FPDS 与 SAM.gov 采购机会。",
  tools: [
    { name: "search_awards", description: "按关键词、机构、NAICS 和日期检索美国联邦合同或拨款。", props: { keyword: S("关键词"), agency: S("授标机构"), naics: S("NAICS 码"), start_date: S("YYYY-MM-DD"), end_date: S("YYYY-MM-DD"), award_types: S("contracts 或 grants"), limit: I("条数") }, handler: (a, e) => searchAwards(a.keyword, a.agency, a.naics, a.start_date, a.end_date, a.award_types ?? "contracts", a.limit) },
    { name: "award_count", description: "统计符合筛选条件的美国联邦授标数量。", props: { keyword: S("关键词"), agency: S("机构"), naics: S("NAICS"), start_date: S("开始日期"), end_date: S("结束日期"), award_types: S("contracts 或 grants") }, handler: (a, e) => awardCount(a.keyword, a.agency, a.naics, a.start_date, a.end_date, a.award_types ?? "contracts") },
    { name: "top_recipients", description: "列出某关键词或机构下获得合同金额最高的承包商。", props: { keyword: S("关键词"), agency: S("机构"), start_date: S("开始日期"), end_date: S("结束日期"), limit: I("条数") }, handler: (a, e) => topRecipients(a.keyword, a.agency, a.start_date, a.end_date, a.limit) },
    { name: "agency_spending", description: "返回美国联邦各机构预算授权金额总览。", props: {}, handler: (a, e) => agencySpending() },
    { name: "search_opportunities", description: "检索 SAM.gov 采购机会；需要配置免费 SAM_API_KEY。", props: { keyword: S("关键词"), limit: I("条数"), posted_days: I("最近多少天") }, required: ["keyword"], handler: (a, e) => searchOpportunities(e, a.keyword, a.limit, a.posted_days) },
    { name: "fpds_search", description: "检索 FPDS-NG ATOM 联邦采购合同记录。", props: { keyword: S("关键词"), limit: I("条数") }, required: ["keyword"], handler: (a) => fpdsSearch(a.keyword, a.limit) },
  ],
};

const clinical: ServerDef = {
  name: "global-clinical",
  title: "全球临床与药品审批",
  instructions: "ClinicalTrials.gov 试验检索与竞争格局、openFDA 药品批准/召回、PubMed 文献检索。",
  tools: [
    { name: "search_trials", description: "按适应症、药物、状态、分期和国家检索全球临床试验。", props: { condition: S("适应症"), intervention: S("药物/干预"), term: S("通用关键词"), status: S("招募状态"), phase: S("分期"), country: S("国家"), limit: I("条数") }, handler: (a) => searchTrials(a.condition, a.intervention, a.term, a.status, a.phase, a.country, a.limit) },
    { name: "trial_detail", description: "按 NCT 号获取试验详情、入组标准、国家和中心数量。", props: { nct_id: S("NCT + 8 位数字") }, required: ["nct_id"], handler: (a) => trialDetail(a.nct_id) },
    { name: "trial_landscape", description: "聚合某适应症的试验分期、状态、年份、申办方和国家竞争格局。", props: { condition: S("适应症"), intervention: S("药物/干预"), max_studies: I("最多扫描条数") }, required: ["condition"], handler: (a) => trialLandscape(a.condition, a.intervention, a.max_studies) },
    { name: "drug_approvals", description: "查询 FDA Drugs@FDA 药品批准、申请人、商品名和最新提交状态。", props: { query: S("商品名或通用名"), limit: I("条数") }, required: ["query"], handler: (a) => drugApprovals(a.query, a.limit) },
    { name: "safety_recalls", description: "查询 openFDA 药品召回与执法记录。", props: { query: S("产品关键词"), limit: I("条数") }, required: ["query"], handler: (a) => safetyRecalls(a.query, a.limit) },
    { name: "literature_search", description: "检索 PubMed 文献并返回标题、期刊、日期、作者和链接。", props: { term: S("检索词"), limit: I("条数"), sort: S("relevance 或 pub_date") }, required: ["term"], handler: (a) => literatureSearch(a.term, a.limit, a.sort) },
  ],
};

const patent: ServerDef = {
  name: "global-patent",
  title: "全球专利 FTO",
  instructions: "专利检索、详情、申请人布局与 FTO 关键词初筛；配置免费 API Key 后可返回真实数据，否则明确标记 sample。",
  tools: [
    { name: "providers_status", description: "查看专利数据 provider、Key 配置和本地示例索引状态。", props: {}, handler: (a, e) => providersStatus(e) },
    { name: "patent_search", description: "按关键词、申请人、日期检索专利；支持 auto/local/uspto_odp/patentsview。", props: { query: S("关键词"), assignee: S("申请人"), date_from: S("YYYY-MM-DD"), date_to: S("YYYY-MM-DD"), limit: I("条数"), provider: S("provider") }, handler: (a, e) => patentSearch(e, a.query, a.assignee, a.date_from, a.date_to, a.limit, a.provider ?? "auto") },
    { name: "patent_detail", description: "按专利号获取详情或精确匹配本地索引。", props: { patent_id: S("专利号"), provider: S("provider") }, required: ["patent_id"], handler: (a, e) => patentDetail(e, a.patent_id, a.provider ?? "auto") },
    { name: "family_lookup", description: "查询专利同族；当前 Worker 未配置 EPO OPS 时返回配置提示。", props: { patent_id: S("专利号") }, required: ["patent_id"], handler: () => familyLookup() },
    { name: "assignee_landscape", description: "聚合当前检索结果中的申请人、年份和 CPC 分布。", props: { query: S("关键词"), assignee: S("申请人"), date_from: S("开始日期"), date_to: S("结束日期"), limit: I("条数") }, handler: (a, e) => assigneeLandscape(e, a.query ?? null, a.assignee ?? null, a.date_from ?? null, a.date_to ?? null, a.limit) },
    { name: "fto_screen", description: "按产品关键词做 FTO 专利初筛并给出关键词重合度和关注等级；不构成法律意见。", props: { product_keywords: S("产品技术关键词"), assignee: S("申请人过滤"), limit: I("条数") }, required: ["product_keywords"], handler: (a, e) => ftoScreen(e, a.product_keywords, a.assignee ?? null, a.limit) },
  ],
};

const bidding: ServerDef = {
  name: "cn-bidding",
  title: "中国招投标商机",
  instructions: "扫描中国政府采购网最近公开招标/中标/询价/更正公告，支持关键词、地域、采购人、详情和竞争者画像。",
  tools: [
    { name: "search_bids", description: "检索中国政府采购网最近公告；支持关键词、地域、采购人、类别、范围和天数过滤。", props: { keyword: S("关键词"), region: S("地域"), buyer: S("采购人"), category: S("all/gkzb/zbgg/xjgg/gzgg"), scope: S("all/zygg/dfgg"), pages: I("每个频道页数"), days: I("最近天数"), limit: I("条数") }, handler: (a) => searchBids(a.keyword, a.region, a.buyer, a.category ?? "all", a.scope ?? "all", a.pages, a.days, a.limit) },
    { name: "bid_detail", description: "抓取 ccgp.gov.cn 公告详情，提取采购人、代理机构、供应商、金额和正文摘要。", props: { url: S("ccgp.gov.cn 公告 URL") }, required: ["url"], handler: (a) => bidDetail(a.url) },
    { name: "bid_stats", description: "聚合最近公告按日期、地域、采购人和公告类型的分布。", props: { keyword: S("关键词"), category: S("类别"), scope: S("范围"), pages: I("页数") }, handler: (a) => bidStats(a.keyword ?? null, a.category ?? "all", a.scope ?? "all", a.pages) },
    { name: "competitor_profile", description: "在最近中标公告详情中查找某供应商的中标记录，会抓取部分详情页。", props: { company: S("供应商名称"), scope: S("范围"), pages: I("页数"), max_details: I("最多检查详情数") }, required: ["company"], handler: (a) => competitorProfile(a.company, a.scope ?? "all", a.pages, a.max_details) },
  ],
};

export const SERVERS: ServerDef[] = [bidding, tariff, trade, govcon, clinical, patent];
export const SERVER_MAP = new Map(SERVERS.map((server) => [server.name, server]));

export function publicTools(server: ServerDef, prefix = "") {
  return server.tools.map((tool) => ({
    name: prefix ? `${prefix}__${tool.name}` : tool.name,
    description: tool.description,
    inputSchema: {
      type: "object",
      properties: tool.props,
      ...(tool.required?.length ? { required: tool.required } : {}),
      additionalProperties: false,
    },
    annotations: {
      readOnlyHint: tool.name !== "competitor_profile",
      destructiveHint: false,
      idempotentHint: ["hts_lookup", "sanctions_screen", "browse", "providers_status"].includes(tool.name),
      openWorldHint: true,
    },
  }));
}

export function allPublicTools() {
  return SERVERS.flatMap((server) => publicTools(server, server.name.replace(/-/g, "_")));
}

export function aggregateToolTarget(name: string) {
  for (const server of SERVERS) {
    const prefix = `${server.name.replace(/-/g, "_")}__`;
    if (!name.startsWith(prefix)) continue;
    return { server: server.name, tool: name.slice(prefix.length) };
  }
  return undefined;
}

export async function callAggregateTool(name: string, args: any, env: Env): Promise<ToolResult> {
  const target = aggregateToolTarget(name);
  if (!target) return fail(`未知工具：${name}`) as ToolResult;
  const tool = SERVER_MAP.get(target.server)?.tools.find((item) => item.name === target.tool);
  if (tool) return tool.handler(args ?? {}, env);
  return fail(`未知工具：${name}`) as ToolResult;
}

export async function callServerTool(serverName: string, name: string, args: any, env: Env): Promise<ToolResult> {
  const server = SERVER_MAP.get(serverName);
  const tool = server?.tools.find((item) => item.name === name);
  if (!tool) return fail(`未知工具：${serverName}/${name}`) as ToolResult;
  return tool.handler(args ?? {}, env);
}
