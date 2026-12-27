# mcphub — 6 个可落地的行业数据 MCP Server

不做独立网站，把行业数据做成**插在大模型里的实时数据外挂**（MCP Server）。本仓库实现了上一轮调研中选定的 6 个方向，每个都是独立可启动的 MCP Server（stdio / streamable-http），也可当普通 Python 库或 CLI 调用。

**已上线（Cloudflare Workers 免费版）**：`https://mcphub.yunqi-studyroom-9f3a.workers.dev/mcp`。单端点聚合 32 个工具；也可按行业使用 `/<server>/mcp` 六个独立端点。无需 API Key，公开只读访问。官方 MCP Registry 名称：`io.github.UPkZ9bC2K8MEvghe/mcphub@1.0.0`。海外公网验收由 [GitHub Actions](https://github.com/UPkZ9bC2K8MEvghe/mcphub/actions/workflows/verify-cloudflare.yml) 自动执行。

调研背景与完整清单见 [`MCP行业数据插件-可落地项目清单.md`](./MCP行业数据插件-可落地项目清单.md)。

English README: [README.en.md](./README.en.md) ｜ 目录提交材料包（免费渠道）: [docs/SUBMISSION_KIT.md](./docs/SUBMISSION_KIT.md)

## 6 个 Server 一览

| Server | 端口 | 方向 | 数据源 | 需要 Key？ | 现状 |
|---|---|---|---|---|---|
| `cn-bidding` | 8011 | 中国招投标商机雷达 | 中国政府采购网 ccgp.gov.cn 公开列表/详情页 | 否 | 实测可用 |
| `cn-tariff` | 8012 | 中国 HS 归类 / 关税 / 进出口 | 365area 税则页 + 随包种子 + UN Comtrade | 否 | 实测可用 |
| `trade-compliance` | 8013 | 全球贸易合规（HTS + 制裁 + 贸易） | 随包美国 HTS 全量 / Chapter 99 / OFAC+UN 名单 + Comtrade | 否 | 离线可用 |
| `us-govcon` | 8014 | 美国政府合同 | USAspending + FPDS（免 Key）+ SAM.gov（需 Key） | SAM 需免费 Key | 可用，USAspending 偶发网络抖动 |
| `global-clinical` | 8015 | 全球临床与药品审批 | ClinicalTrials.gov v2 + openFDA + PubMed | 否 | 实测可用 |
| `global-patent` | 8016 | 全球专利 FTO | USPTO ODP / EPO OPS / PatentsView / 本地 FTS | 专利源需免费 Key | 无 Key 时仅本地示例索引（`sample=true`） |

所有工具返回统一结构：成功 `{ok: true, data, source, as_of, warnings?}`，失败 `{ok: false, error, hint?, as_of, source?}`，不抛异常给模型，便于 LLM 自行纠错。

## 目录结构

```
mcphub/
  config.py            # 路径 / UA / 超时 / 限速 / Key 读取
  http.py              # httpx 封装：按 host 限速、重试退避、SQLite 磁盘缓存
  store.py             # SQLite + zlib 缓存
  envelope.py          # 统一返回结构 ok()/fail()
  server.py            # FastMCP 启动器（stdio / http + 鉴权/限流 + /healthz）
  middleware.py        # 多 API Key 鉴权 + 每 Key 每分钟限流
  gateway.py           # 聚合网关：6 个 Server 单端口 /<name>/mcp
  cli.py               # 命令行：list / tools / call / serve / gateway
  servers/             # 6 个 Server（每个含 TOOLS 字典与 build()）
  data/                # 随包离线数据（HTS、制裁名单、中国 HS 种子、示例专利…）
scripts/build_data.py  # 可复现地重建 data/ 下的随包数据
scripts/verify_deploy.py # 上线验收：健康检查 + 鉴权 + 6 个端点连通 + 示例调用
Dockerfile / docker-compose.yml / Caddyfile / render.yaml / deploy/  # 部署编排
tests/                 # 40 项 pytest（解析逻辑 + 离线数据 + mock 请求 + 网关）
docs/                  # 数据源、合规、部署、Cloudflare 说明
```

## 快速开始

环境：Python ≥ 3.11（本机 3.14 验证）。

```powershell
pip install -r requirements.txt
cd "D:\F盘（文件）\codex 项目文件\测试"
```

### 1) 用 CLI 直接验证工具

```powershell
python -m mcphub.cli list
python -m mcphub.cli tools trade-compliance
python -m mcphub.cli call cn-tariff hs_detail code=8517130000
python -m mcphub.cli call cn-tariff duty_calc code=8517130000 amount=10000
python -m mcphub.cli call trade-compliance sanctions_screen name="HUAWEI"
python -m mcphub.cli call global-clinical drug_approvals query=aspirin
python -m mcphub.cli call global-patent fto_screen product_keywords="wireless charging"
```

参数写成 `key=value`，值会按 JSON 解析（数字/布尔/列表）否则按字符串。

### 2) 以 stdio 接入 MCP 客户端（Claude Desktop / Cursor / Codex）

客户端配置里加一段（`cwd` 换成本机实际路径）：

```json
{
  "mcpServers": {
    "cn-tariff": {
      "command": "python",
      "args": ["-m", "mcphub.cli", "serve", "cn-tariff"],
      "cwd": "D:\\F盘（文件）\\codex 项目文件\\测试"
    }
  }
}
```

要一次接 6 个，就复制 6 段，只改 `args` 里的 server 名（`cn-bidding` / `cn-tariff` / `trade-compliance` / `us-govcon` / `global-clinical` / `global-patent`）。

### 3) 以 HTTP 方式对外提供（streamable-http）

```powershell
python -m mcphub.cli serve cn-bidding --transport http --port 8011
python -m mcphub.cli serve trade-compliance --transport http --port 8013 --api-key "your-secret"
```

- 端点：`http://127.0.0.1:<port>/mcp`
- 设了 `--api-key`（或环境变量 `MCP_API_KEY`）后，请求需带 `x-api-key: <key>` 或 `Authorization: Bearer <key>`，否则 401。
- 也可以直接 `python -m mcphub.servers.cn_bidding --transport http`（每个模块自带 `__main__`）。

### 4) 环境变量

复制 `.env.example` 内容到你的 shell 环境（代码不自动加载 `.env`，用 `$env:KEY="v"` 设置即可）。

| 变量 | 作用 |
|---|---|
| `MCP_TRANSPORT` / `MCP_HOST` / `MCP_PORT` / `MCP_API_KEY` | 启动方式与鉴权 |
| `MCP_API_KEYS` | 多个 API Key（逗号分隔），与 `MCP_API_KEY` 合并 |
| `MCP_RATE_LIMIT` | 每个 Key 每分钟最多请求数，0 不限（超限返回 429） |
| `MCP_STATELESS` / `MCP_JSON_RESPONSE` | 无状态模式（多副本） / JSON 响应替代 SSE |
| `MCP_ALLOWED_HOSTS` | 可选：逗号分隔的允许 Host（默认关闭 Host 校验，便于放在域名/反向代理后） |
| `MCPHUB_CACHE_DIR` | 磁盘缓存目录（默认 `~/.mcphub`） |
| `MCPHUB_CACHE_TTL` / `MCPHUB_TIMEOUT` / `MCPHUB_MIN_INTERVAL` / `MCPHUB_USER_AGENT` | 缓存秒数 / 超时 / 每域名最小请求间隔 / UA |
| `SAM_API_KEY` | SAM.gov 采购机会（免费申请） |
| `USPTO_API_KEY` / `EPO_OPS_KEY`+`EPO_OPS_SECRET` / `PATENTSVIEW_API_KEY` | 专利 provider，任一即可 |

## 部署上线

### Cloudflare Workers（已部署，固定 HTTPS 地址）

```powershell
# 安装 Worker 依赖
npm install --prefix workers

# 部署（需要 CLOUDFLARE_API_TOKEN 与 CLOUDFLARE_ACCOUNT_ID）
npx --prefix workers wrangler deploy --config workers/wrangler.jsonc
```

- 主端点：`https://mcphub.yunqi-studyroom-9f3a.workers.dev/mcp`（32 个工具，带行业前缀）
- 行业端点：`https://mcphub.yunqi-studyroom-9f3a.workers.dev/<server>/mcp`
- 健康/隐私/样例：`/healthz`、`/privacy`、`/r/sample`
- HTS 29,861 条与制裁名单 7,250 条存放在 D1；Worker 打包仅约 52 KiB（gzip）。
- 用量统计：Worker 将 MCP 请求与工具调用按 UTC 日期、行业 Server、工具名累计写入 D1 `usage_daily`。
- 每周报告：运行 `python scripts/weekly_usage_report.py`，生成最近 7 天总览、6 个行业明细、Top 工具和每日趋势；本机已设置每周一 09:00 自动发送到当前 Codex 对话。
- `*.workers.dev` 在中国大陆可能无法直连。海外 Claude/Codex/Cursor 与 MCP 目录正常；国内正式使用需在 Cloudflare 绑定自定义域名。

**Claude Code 直接连接**：

```powershell
claude mcp add --scope user --transport http mcphub-industry https://mcphub.yunqi-studyroom-9f3a.workers.dev/mcp
```

**Codex / 通用 Streamable HTTP 客户端**：URL 填 `https://mcphub.yunqi-studyroom-9f3a.workers.dev/mcp`。只支持 stdio 的客户端用 `npx -y mcp-remote <URL>` 桥接。

### 自托管聚合网关

也可用**聚合网关**：一个域名、一个端口，6 个端点 `https://<域名>/<server>/mcp`，统一 `x-api-key` 鉴权与限流。

```powershell
# 本机起网关
python -m mcphub.cli gateway --host 127.0.0.1 --port 8080 --api-key "your-key"

# 验收（健康检查 + 鉴权 + 6 个端点 + 一次真实调用）
python scripts/verify_deploy.py http://127.0.0.1:8080 --key your-key --call 'cn-tariff:hs_detail:{"code":"8517130000"}'
```

- 完整上线步骤（VPS + Docker Compose + Caddy、systemd、用户接入配置、运维、计费）：[docs/DEPLOYMENT.md](./docs/DEPLOYMENT.md)
- Cloudflare 方案、Workers 重写差别与 Tunnel：[docs/CLOUDFLARE.md](./docs/CLOUDFLARE.md)
- 一条命令起全套：`cp .env.example .env`（填 `MCP_API_KEYS`、`MCP_DOMAIN`）→ `docker compose up -d --build`
- **没有自有域名**：内测用 Cloudflare quick tunnel（`cloudflared tunnel --url http://127.0.0.1:8080`，免账号）；要固定地址用 Render 免费档（`render.yaml`，得到 `https://<name>.onrender.com`，逐步操作见 [docs/RENDER.md](./docs/RENDER.md)）。Cloudflare 相关见 [docs/CLOUDFLARE.md](./docs/CLOUDFLARE.md) 2.4 节。

## 工具清单

### `cn-bidding` 中国招投标商机雷达
数据来自 ccgp.gov.cn 公开列表页扫描（不走站内搜索，规避"频繁访问"限制）+ 详情页解析；列表缓存 10 分钟、详情 7 天。

| 工具 | 作用 |
|---|---|
| `search_bids(keyword, region, buyer, category, scope, pages, days, limit)` | 按关键词/地域/采购人/公告类型/天数筛选公告 |
| `bid_detail(url)` | 抓单条公告：概要字段 + 中标供应商/金额 + 正文摘要 |
| `bid_stats(keyword, category, scope, pages)` | 按公告类型、地域、采购人、金额区间聚合统计 |
| `competitor_profile(company, scope, pages, max_details)` | 某供应商的历史中标记录与画像 |

### `cn-tariff` 中国 HS 归类 / 关税 / 进出口
| 工具 | 作用 |
|---|---|
| `search_hs(query, limit)` | 关键词检索中国 HS 编码（本地种子 + 365area 关键词页合并） |
| `hs_detail(code)` | 中国税则明细：最惠国/普通/暂定税率、增值税、消费税、监管条件、申报要素 |
| `duty_calc(code, amount, mode, quantity, rate_type)` | 进口/出口税费测算 |
| `trade_stats(hs_code, reporter, partner, period, flow)` | UN Comtrade 年度 HS 6 位进出口额 |

### `trade-compliance` 全球贸易合规
离线数据：美国 HTS 全量 29,861 行、Chapter 99 附加税、OFAC SDN + UN 制裁名单 7,250 条；可在线刷新。

| 工具 | 作用 |
|---|---|
| `hts_lookup(query, limit)` | 按编码前缀或关键词查美国 HTS |
| `additional_duties(origin, include_ended)` | 某原产国适用的 Chapter 99 附加税（301/232 等，含状态） |
| `duty_calc(hts_code, value_usd, origin, added_percent, include_fees)` | 到岸关税测算：MFN + 指定附加税 + MPF/HMF |
| `sanctions_screen(name, threshold, limit)` | OFAC + UN 名单模糊筛查（带阈值，返回匹配项与依据） |
| `sanctions_refresh()` | 从 OFAC / UN 官方源拉取并重建本地名单（约 1–3 分钟） |
| `trade_stats(hs_code, reporter, partner, period, flow)` | Comtrade 双边贸易额 |

### `us-govcon` 美国政府合同
| 工具 | 作用 |
|---|---|
| `search_awards(keyword, agency, naics, start_date, end_date, award_types, limit)` | 搜合同/拨款/贷款等（USAspending，免 Key） |
| `award_count(...)` | 同条件计数与金额汇总 |
| `top_recipients(keyword, agency, start_date, end_date, limit)` | 某关键词/机构下拿钱最多的承包商 |
| `agency_spending()` | 联邦机构预算/支出总览 |
| `search_opportunities(keyword, limit, posted_days)` | SAM.gov 采购机会（需 `SAM_API_KEY`，缺失时友好报错） |
| `fpds_search(keyword, limit)` | FPDS 合同数据（ATOM feed，免 Key） |

### `global-clinical` 全球临床与药品审批
| 工具 | 作用 |
|---|---|
| `search_trials(condition, intervention, term, status, phase, country, limit)` | ClinicalTrials.gov v2 检索 |
| `trial_detail(nct_id)` | 单条试验详情 |
| `trial_landscape(condition, intervention, max_studies)` | 按分期/状态/年份/申办方/国家聚合的赛道概览 |
| `drug_approvals(query, limit)` | drugs@FDA 审批信息 |
| `safety_recalls(query, limit)` | FDA 药品/器械召回与执法记录 |
| `literature_search(term, limit, sort)` | PubMed 文献检索 |

### `global-patent` 全球专利 FTO
Provider 链按配置自动选择：USPTO ODP → EPO OPS → PatentsView → 本地 FTS。

| 工具 | 作用 |
|---|---|
| `providers_status()` | 查看当前可用的专利 provider 与 Key 配置情况 |
| `patent_search(query, assignee, date_from, date_to, limit, provider)` | 专利检索 |
| `patent_detail(patent_id, provider)` | 专利详情（按公开号匹配，自动回退 provider） |
| `family_lookup(patent_id)` | 同族专利（需 EPO OPS Key） |
| `assignee_landscape(query, assignee, date_from, date_to, limit)` | 申请人/年度/CPC 分布 |
| `fto_screen(product_keywords, assignee, limit)` | FTO 粗筛：关键词命中 + 关注度打分 |

> 注意：**未配置任何专利 Key 时**，`patent_search` / `fto_screen` 走的是随包 `patent_seed.json`（仅 6 条、标注 `sample=true` 的示例数据），只能验证链路，**不能用于真实 FTO 结论**。配置任一免费 Key 后即切换真实数据。

## 数据构建与更新

`mcphub/data/` 下的随包数据可由脚本重建（原始文件优先取 `%TEMP%`，否则从 jsDelivr 下载）：

```powershell
python scripts/build_data.py                 # 全部重建
python scripts/build_data.py --skip-cn --skip-sanctions
```

制裁名单在线刷新：`python -m mcphub.cli call trade-compliance sanctions_refresh`。

各数据源的端点、鉴权、许可与限制见 [`docs/DATA_SOURCES.md`](./docs/DATA_SOURCES.md)。

## 测试

```powershell
python -m pytest -q
```

当前 40 项全部通过（解析逻辑、离线数据检索、mock 网络请求、无 Key 报错路径、聚合网关鉴权/限流）。测试不访问外网。

## 已知限制与实测状态

- 本机网络下已实测 21 个工具：除 `us-govcon.search_awards` / `top_recipients` 因 USAspending API 的 TLS 握手在部分网络下不稳定（代码会返回 `ok:false` 与 hint，不会崩溃）外均正常。
- 中国政府采购网站内搜索接口对机房 IP 限流，本实现改为列表页扫描 + 关键词过滤，召回依赖扫描页数（`pages` 参数）。
- 365area 为第三方整理页，税率以海关/税则委官方发布为准；随包仅 29 个热门码，其余在线按需取。
- HTS / Chapter 99 随包数据为构建时快照，税率与附加税政策会变，正式用途请定期重建或核对官方。
- 制裁名单刷新需 1–3 分钟（OFAC 与 UN 源较慢）；模糊筛查为名称匹配，不等于法律意义上的制裁判定。
- 专利在无 Key 时只有示例数据；本机网络对 Google Patents / Espacenet / WIPO 不可达，因此未内置抓取。
- `MCPHUB_CACHE_DIR` 默认 `~/.mcphub/cache.sqlite`，缓存可按 TTL 过期；工具内对列表/详情分别设定 TTL。

## 合规与免责

使用前请阅读 [`docs/COMPLIANCE.md`](./docs/COMPLIANCE.md)。要点：仅抓取公开页面并限速缓存；不绕过登录/付费墙；制裁筛查、FTO、医疗与关税结果均为信息参考，不构成法律、医疗或投资意见，正式决策请以官方源与专业人士为准。

## 后续方向

- 给 `global-patent` 接上 USPTO ODP 或 EPO OPS 免费 Key，替换示例索引。
- 为 `us-govcon` 申请 `SAM_API_KEY`，补全采购机会（opportunities）能力。
- 接入真实用户体系（一用户一 Key + 用量统计）与 Stripe / x402 按次计费。
- 增加 x402 / Stripe 按次计费网关（贸易合规与政府合同最适合按次收费）。
- 把 6 个 Server 打包发布到 PyPI / Docker，降低接入成本。
- 按调研清单继续扩展：政策补贴、电力碳价、集采医保、农产品价格、全球公司情报。
