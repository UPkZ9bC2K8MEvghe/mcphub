import type { Env, ToolResult } from "./types";
import { fail } from "./util";
import {
  SERVERS, SERVER_MAP, aggregateToolTarget, allPublicTools, callAggregateTool, callServerTool, publicTools,
} from "./servers";

const VERSION = "1.0.0";
const PROTOCOLS = ["2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26"];
const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
};
const SECURITY_HEADERS = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
  "x-frame-options": "DENY",
  "access-control-allow-origin": "*",
  "access-control-allow-headers": "content-type, accept, authorization, x-api-key, mcp-protocol-version, mcp-session-id, last-event-id",
  "access-control-allow-methods": "GET, POST, OPTIONS",
};
const hitLog = new Map<string, number[]>();

function response(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), { status, headers: { ...JSON_HEADERS, ...SECURITY_HEADERS } });
}

function allowed(env: Env, request: Request): boolean {
  const configured = (env.MCP_API_KEYS ?? "").split(",").map((key) => key.trim()).filter(Boolean);
  if (!configured.length) return true;
  const headerKey = request.headers.get("x-api-key")?.trim() ?? "";
  const bearer = (request.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "").trim();
  return configured.includes(headerKey) || configured.includes(bearer);
}

function rateAllowed(request: Request): boolean {
  const ip = request.headers.get("cf-connecting-ip") ?? "unknown";
  const now = Date.now();
  const recent = (hitLog.get(ip) ?? []).filter((timestamp) => now - timestamp < 60_000);
  if (recent.length >= 120) return false;
  recent.push(now);
  hitLog.set(ip, recent);
  if (hitLog.size > 5000) {
    for (const [key, values] of hitLog) {
      if (!values.some((timestamp) => now - timestamp < 60_000)) hitLog.delete(key);
    }
  }
  return true;
}

function textContent(result: ToolResult) {
  return {
    isError: !result.ok,
    content: [{ type: "text", text: JSON.stringify(result) }],
  };
}

function serverInfo(name: string, title: string) {
  return { name, title, version: VERSION };
}

function incrementStatement(env: Env, day: string, server: string, kind: string, name: string) {
  return env.DB.prepare(
    `INSERT INTO usage_daily(day,server,kind,name,count) VALUES (?,?,?,?,1)
     ON CONFLICT(day,server,kind,name) DO UPDATE SET count=count+1`,
  ).bind(day, server, kind, name);
}

function recordRequest(
  ctx: ExecutionContext,
  env: Env,
  server: string,
  method: string,
  toolName?: string,
) {
  const day = new Date().toISOString().slice(0, 10);
  const statements = [incrementStatement(env, day, server, "request", method)];
  if (toolName !== undefined) {
    statements.push(incrementStatement(env, day, server, "tool_call", toolName));
  }
  ctx.waitUntil(
    env.DB.batch(statements).catch((error) => console.error("[mcphub] usage tracking failed", error)),
  );
}

async function rpc(message: any, env: Env, routeServer: string | null, ctx?: ExecutionContext) {
  if (!message || typeof message !== "object" || Array.isArray(message)) {
    return { jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid Request" } };
  }
  const { id, method, params } = message;
  const notification = id === undefined;
  const reply = (result: unknown) => notification ? null : { jsonrpc: "2.0", id, result };
  const error = (code: number, messageText: string) =>
    notification ? null : { jsonrpc: "2.0", id, error: { code, message: messageText } };
  if (typeof method !== "string") return error(-32600, "Invalid Request");
  if (method.startsWith("notifications/")) return null;

  const server = routeServer ? SERVER_MAP.get(routeServer) : undefined;
  if (ctx) {
    if (method === "tools/call") {
      const toolName = typeof params?.name === "string" ? params.name : "";
      const target = routeServer
        ? { server: routeServer, tool: toolName }
        : aggregateToolTarget(toolName) ?? { server: "aggregate", tool: toolName };
      recordRequest(ctx, env, target.server, method, target.tool);
    } else {
      recordRequest(ctx, env, routeServer ?? "aggregate", method);
    }
  }
  if (method === "initialize") {
    const requested = typeof params?.protocolVersion === "string" ? params.protocolVersion : "";
    const protocolVersion = PROTOCOLS.includes(requested) ? requested : "2025-06-18";
    const name = server?.name ?? "mcphub-industry";
    const title = server?.title ?? "MCPHub 行业数据";
    return reply({
      protocolVersion,
      capabilities: { tools: { listChanged: false } },
      serverInfo: serverInfo(name, title),
      instructions: server?.instructions
        ?? "6 类实时行业数据：中国招投标、HS/关税、全球贸易合规、美国政府合同、全球临床与药品审批、全球专利 FTO。工具名前缀表示所属行业服务器。",
    });
  }
  if (method === "ping") return reply({});
  if (method === "tools/list") {
    return reply({ tools: server ? publicTools(server) : allPublicTools() });
  }
  if (method === "tools/call") {
    const name = typeof params?.name === "string" ? params.name : "";
    const args = params?.arguments && typeof params.arguments === "object" ? params.arguments : {};
    try {
      const result = routeServer
        ? await callServerTool(routeServer, name, args, env)
        : await callAggregateTool(name, args, env);
      return reply(textContent(result));
    } catch (caught) {
      console.error("[mcphub] tool call failed", name, caught);
      return reply(textContent(fail(`工具执行失败：${String(caught)}`)));
    }
  }
  return error(-32601, `Method not found: ${method}`);
}

async function handleMcp(
  request: Request,
  env: Env,
  routeServer: string | null,
  ctx: ExecutionContext,
): Promise<Response> {
  if (request.method === "GET") {
    return response({ error: { code: "METHOD_NOT_ALLOWED", message: "Stateless MCP endpoint: POST JSON-RPC 2.0. Server-initiated SSE is not enabled." } }, 405);
  }
  if (request.method !== "POST") {
    return response({ error: { code: "METHOD_NOT_ALLOWED", message: "Use POST." } }, 405);
  }
  let body: any;
  try {
    const raw = await request.text();
    if (raw.length > 64_000) return response({ error: { code: "TOO_LARGE", message: "Request body too large." } }, 413);
    body = raw ? JSON.parse(raw) : {};
  } catch {
    return response({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400);
  }
  if (Array.isArray(body)) {
    const results = [];
    for (const item of body) {
      const result = await rpc(item, env, routeServer, ctx);
      if (result !== null) results.push(result);
    }
    return results.length ? response(results) : new Response(null, { status: 202, headers: SECURITY_HEADERS });
  }
  const result = await rpc(body, env, routeServer, ctx);
  return result === null
    ? new Response(null, { status: 202, headers: SECURITY_HEADERS })
    : response(result);
}

async function recordDiagnostic(env: Env, payload: unknown): Promise<void> {
  await env.DB.prepare("INSERT INTO diagnostics(ran_at, payload) VALUES (?, ?)")
    .bind(new Date().toISOString(), JSON.stringify(payload))
    .run();
}

function summary(result: ToolResult) {
  return {
    ok: result.ok,
    source: result.source ?? null,
    error: result.error ?? null,
    warning_count: result.warnings?.length ?? 0,
  };
}

async function runDiagnostics(env: Env): Promise<void> {
  const countRow = await env.DB.prepare("SELECT COUNT(*) AS count FROM diagnostics").first<{ count: number }>();
  const stage = Number(countRow?.count ?? 0);
  if (stage === 0) {
    const protocols: Record<string, unknown> = {};
    for (const server of SERVERS) {
      const listed: any = await rpc({ jsonrpc: "2.0", id: 1, method: "tools/list" }, env, server.name);
      const initialized: any = await rpc({
        jsonrpc: "2.0", id: 1, method: "initialize",
        params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "cloudflare-selftest", version: "1" } },
      }, env, server.name);
      protocols[server.name] = {
        tools: listed?.result?.tools?.length ?? 0,
        protocol: initialized?.result?.protocolVersion ?? null,
      };
    }
    const aggregate: any = await rpc({ jsonrpc: "2.0", id: 1, method: "tools/list" }, env, null);
    const hts = await callServerTool("trade-compliance", "hts_lookup", { query: "85076000", limit: 2 }, env);
    await recordDiagnostic(env, {
      stage: 0,
      protocols,
      aggregate_tools: aggregate?.result?.tools?.length ?? 0,
      hts: { ...summary(hts), returned: (hts.data as any)?.returned ?? null },
    });
    return;
  }
  if (stage === 1) {
    const sanctions = await callServerTool("trade-compliance", "sanctions_screen", { name: "AEROCARIBBEAN AIRLINES" }, env);
    await recordDiagnostic(env, {
      stage: 1,
      sanctions: { ...summary(sanctions), matches: (sanctions.data as any)?.match_count ?? null },
    });
    return;
  }
  if (stage === 2) {
    const trials = await callServerTool("global-clinical", "search_trials", { condition: "melanoma", limit: 2 }, env);
    await recordDiagnostic(env, { stage: 2, trials: summary(trials) });
    return;
  }
  if (stage === 3) {
    const awards = await callServerTool("us-govcon", "search_awards", { keyword: "cybersecurity", limit: 2 }, env);
    await recordDiagnostic(env, { stage: 3, awards: summary(awards) });
    return;
  }
  if (stage === 4) {
    const patents = await callServerTool("global-patent", "fto_screen", { product_keywords: "solid state battery", limit: 3 }, env);
    await recordDiagnostic(env, {
      stage: 4,
      patents: { ...summary(patents), candidates: (patents.data as any)?.candidates?.length ?? null },
    });
    return;
  }
  if (stage === 5) {
    const tariff = await callServerTool("cn-tariff", "duty_calc", { code: "8517130000", amount: 1000 }, env);
    await recordDiagnostic(env, { stage: 5, tariff: summary(tariff) });
    return;
  }
  if (stage === 6) {
    const bids = await callServerTool("cn-bidding", "search_bids", { keyword: "服务器", pages: 1, limit: 2 }, env);
    await recordDiagnostic(env, { stage: 6, bidding: summary(bids) });
  }
}

function landing(): Response {
  const rows = SERVERS.map((server) =>
    `<tr><td><code>/${server.name}/mcp</code></td><td>${server.title}</td><td>${server.tools.length}</td></tr>`,
  ).join("");
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MCPHub 行业数据</title><style>body{font:16px/1.65 system-ui,sans-serif;max-width:900px;margin:48px auto;padding:0 20px;color:#182026}h1{font-size:34px;margin-bottom:4px}p{color:#52606d}code{background:#f1f5f9;padding:2px 6px;border-radius:4px}table{border-collapse:collapse;width:100%;margin:24px 0}td,th{padding:10px;border-bottom:1px solid #e2e8f0;text-align:left}.box{background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:18px}pre{overflow:auto;background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px}</style></head><body><h1>MCPHub 行业数据</h1><p>给大模型使用的实时行业数据 MCP：招投标、关税合规、政府采购、临床审批、专利 FTO。</p><div class="box"><strong>一条连接使用全部工具：</strong><code>${"${origin}"}/mcp</code>（32 个工具，名称带服务器前缀）<br><strong>按行业单独连接：</strong>下表 6 个端点。无需注册、无需 API Key。</div><table><thead><tr><th>Streamable HTTP 端点</th><th>行业</th><th>工具数</th></tr>${rows}</table><p>协议：MCP Streamable HTTP，stateless POST JSON-RPC 2.0。也可用 <code>npx -y mcp-remote ${"${origin}"}/mcp</code> 接入只支持 stdio 的客户端。</p><p><a href="/privacy">隐私说明</a> · <a href="/healthz">健康检查</a> · <a href="/r/sample">样例返回</a></p></body></html>`.replaceAll("${origin}", "https://mcphub.yunqi-studyroom-9f3a.workers.dev");
  return new Response(html, {
    headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=300", ...SECURITY_HEADERS },
  });
}

function privacy(): Response {
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>隐私说明 - MCPHub</title><style>body{font:16px/1.75 system-ui,sans-serif;max-width:780px;margin:48px auto;padding:0 20px;color:#182026}p,li{color:#334155}</style></head><body><h1>隐私说明</h1><p>更新日期：2026-12-27</p><p>MCPHub 是面向大模型的行业数据查询服务。当前版本无需注册，不收集姓名、邮箱或账号信息，也不在 Worker 中保存用户查询内容。</p><h2>请求处理</h2><ul><li>为了让大模型调用工具，工具参数会发送给对应的官方/公开数据源，例如 ClinicalTrials.gov、openFDA、PubMed、USAspending、FPCS、中国政府采购网、UN Comtrade。</li><li>Cloudflare 可能按其标准政策记录短期访问日志；本服务只使用 IP 做短时内存限流。</li><li>制裁筛查输入不会写入 D1；D1 只保存公开的 HTS 与制裁名单静态数据。</li></ul><h2>数据用途与限制</h2><p>查询结果仅供信息检索。关税、制裁、临床和专利结论不构成法律、医疗或投资意见，请以官方源和专业人士复核为准。</p><p><a href="/">返回首页</a></p></body></html>`;
  return new Response(html, { headers: { "content-type": "text/html; charset=utf-8", ...SECURITY_HEADERS } });
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: SECURITY_HEADERS });
    if (url.pathname === "/" || url.pathname === "/index.html") return landing();
    if (url.pathname === "/privacy") return privacy();
    if (url.pathname === "/healthz" || url.pathname === "/api/health") {
      return response({ ok: true, service: "mcphub-industry", version: VERSION, runtime: "cloudflare-workers", servers: SERVERS.length, tools: allPublicTools().length, time: new Date().toISOString() });
    }
    if (url.pathname === "/r/sample") {
      return response({
        note: "样例结构；实时数据请在 MCP 中调用工具。",
        tool: "trade_compliance__hts_lookup",
        result: {
          ok: true,
          data: { query: "85076000", returned: 1, items: [{ code: "8507.60.00", digits: "85076000", description: "Lithium-ion accumulators" }] },
          source: "USITC HTS",
          as_of: "2026-12-27T00:00:00Z",
        },
      });
    }
    if (url.pathname === "/mcp" || url.pathname === "/mcp/") {
      if (!allowed(env, request)) return response({ error: { code: "UNAUTHORIZED", message: "Missing or invalid API key." } }, 401);
      if (!rateAllowed(request)) return response({ error: { code: "RATE_LIMITED", message: "Too many requests; limit is 120/minute per IP." } }, 429);
      return handleMcp(request, env, null, ctx);
    }
    const match = url.pathname.match(/^\/([a-z0-9-]+)\/mcp\/?$/);
    if (match && SERVER_MAP.has(match[1])) {
      if (!allowed(env, request)) return response({ error: { code: "UNAUTHORIZED", message: "Missing or invalid API key." } }, 401);
      if (!rateAllowed(request)) return response({ error: { code: "RATE_LIMITED", message: "Too many requests; limit is 120/minute per IP." } }, 429);
      return handleMcp(request, env, match[1], ctx);
    }
    return response({ error: { code: "NOT_FOUND", message: "Not found. Try /healthz or /mcp." } }, 404);
  },
  async scheduled(_controller: ScheduledController, env: Env, ctx: ExecutionContext): Promise<void> {
    ctx.waitUntil(runDiagnostics(env));
  },
};
