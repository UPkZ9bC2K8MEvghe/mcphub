# MCP 目录免费提交材料包（SUBMISSION KIT）

> 平台入口与要求在 2026-12-26/27 实测核对，以各站当日页面为准。
> 原则：**全部只走免费通道**，$29 / $39 / $19 的加急/featured 都不买。

## 0. 当前进度（自动已完成 / 还需账号登录）

**已自动完成**
- GitHub 公开仓库：https://github.com/UPkZ9bC2K8MEvghe/mcphub （MIT LICENSE、英文 README、topics、本材料包）
- 经公网 HTTPS 隧道完整验收：`/healthz` 200、无 Key 401、6 个端点 32 个工具可列出、`sanctions_screen` 真实调用成功（`scripts/demo_tunnel.py`，临时地址，见 `docs/DEPLOYMENT.md` 方案 B2）
- 修复部署阻断问题：放在域名/反向代理后曾被 FastMCP 的 Host 校验拦下（`421 Invalid Host header`），现默认关闭（可用 `MCP_ALLOWED_HOSTS` 收紧），41 项测试通过

**还需要账号登录才能完成（命令行代不了）**

| 动作 | 为什么必须登录 |
|---|---|
| Render 部署（固定 `https://<name>.onrender.com`） | Render 只支持 GitHub OAuth 登录 + 邮箱验证，本机没有 Render 凭据/API Key |
| MCP Hunter 提交 | 提交页第一步就是 GitHub OAuth 登录（`GET /auth/github`） |
| ModelScope 广场提交 | 需要魔搭账号（手机号/实名） |
| mcpservers.org 提交 | 纯网页 React 表单（TanStack server function），没有公开 API |
| MCP Market 免费提交 | 前端代码确认当前表单只发 `tier:"paid"`（$29 checkout），**没有免费入口**，不付费 |
| awesome-mcp-servers PR | CONTRIBUTING 要求 Glama listing 回链；目前 `glama.ai/mcp/servers/UPkZ9bC2K8MEvghe/mcphub` 仍是 404（badge 显示 not listed），等自动收录后可用 `gh` 直接开 PR |
| Smithery | 已并入 Arcade，无公开提交入口 |

**拿到 Render 域名后要替换的占位符**（在 `README.en.md` / `README.md` 中）：

| 占位符 | 替换为 |
|---|---|
| `<YOUR_HOST>` / `<host>` | Render 域名（如 `mcphub-xxxx.onrender.com`，不带 `https://`） |
| demo key | 在 Render 的 `MCP_API_KEYS` 里加一个公开 demo key（与正式 key 逗号分隔，各自独立限流） |

## 1. 平台核对结果（2026-12-27）

| 平台 | 提交入口 | 费用 | 实测要点 | 现在状态 |
|---|---|---|---|---|
| **MCP Market** | https://mcpmarket.com/submit | 页面写免费，**实测表单只走 $29 付费 checkout** | 前端代码：`POST /api/submit-url {tier:"paid"}` 后跳转 checkout；有 GitHub repo / Remote MCP 两个选项 | 不提交（不付费），等自然收录 |
| **mcpservers.org** | https://mcpservers.org/submit | 免费（约 2 周审核）；$39 加急不买 | 网页表单字段：Server Name / Category（下拉）/ Short Description / Repository, Website or Documentation / Official MCP Registry Name（可选）/ 勾选 *This server supports remote connections* / Contact Email / 选 **Free** | 需浏览器提交，字段照抄第 2 节 |
| **MCP Hunter** | https://mcp-hunter.com/submit | 免费，每周 10 个免费名额；$19 只是永久 dofollow 链接 + 高亮，不买 | 需 GitHub 登录；它会给 **Streamable HTTP 端点发真实请求**生成带日期的 `tools/list` 回执（≥3 个工具进 sitemap），或提交 stdio 命令 | 需 GitHub 登录；另有 `mcphunter.com` 搜索型目录可顺手提交 |
| **Smithery** | smithery.ai | — | **"Smithery · MCP servers, now part of Arcade"**，MCP Proxy/托管身份 10 月 31 日关停；`/submit` `/publish` `/docs` 均 404 | 暂缓 |
| **awesome-mcp-servers** | https://github.com/punkpeye/awesome-mcp-servers 提 PR | 免费 | PR 必须附 Glama listing 回链（README badge 或官网回链，PR 描述注明）；仓库必须公开且可本地运行；按字母序一行；分类 `### 🔎 Search & Data Extraction` | 等 Glama 收录（当前 404）后由 gh 提 PR |
| **ModelScope MCP 广场** | https://modelscope.cn/mcp | 免费 | 需登录魔搭账号；页面为 SPA，按「提交 MCP / 创建 MCP」入口填写 | 需登录 |

> 官方 MCP Registry（registry.modelcontextprotocol.io）也是免费渠道，`mcpservers.org` 有「Official MCP Registry Name」字段可关联；等前面跑通后再考虑。

## 2. 可直接粘贴的文案

### 2.1 基础字段

| 字段 | 内容 |
|---|---|
| Server name | `mcphub` |
| Tagline（≤80 字符） | `Six industry-data MCP servers: tenders, tariffs, sanctions, gov contracts, trials, patents.` |
| Short description（≤160 字符） | `Live industry-data MCP: China tenders, China HS tariffs, US HTS + sanctions screening, US federal contracts, clinical trials/FDA, and patent FTO.` |
| Category（mcpservers.org 下拉） | `Other`（多行业数据；选 `Search` 也说得通） |
| Category（awesome-mcp-servers） | `### 🔎 Search & Data Extraction` |
| Tags | `mcp`, `mcp-server`, `industry-data`, `trade-compliance`, `tariffs`, `sanctions`, `government-contracts`, `clinical-trials`, `patents`, `china` |
| Repository | `https://github.com/UPkZ9bC2K8MEvghe/mcphub` |
| Checkbox | ✅ This server supports remote connections |
| Contact email | `<你的邮箱>` |
| 远程地址 | `https://<host>/cn-bidding/mcp`、`/cn-tariff/mcp`、`/trade-compliance/mcp`、`/us-govcon/mcp`、`/global-clinical/mcp`、`/global-patent/mcp` |
| 认证方式 | Header `x-api-key: <demo key>`（或 `Authorization: Bearer <demo key>`）；README 写清申请正式 key 的方式（邮箱/GitHub issue） |

### 2.2 英文长描述（各平台 description 栏直接粘）

> mcphub is a set of six Streamable-HTTP MCP servers that give AI agents live industry data with a unified `{ok, data, source, as_of, warnings}` response envelope. Servers: `cn-bidding` (China government procurement and tender opportunities from ccgp.gov.cn), `cn-tariff` (China HS codes, import duty/VAT/rebate calculator, UN Comtrade trade stats), `trade-compliance` (US HTS lookup, Section 301/232 additional duties, duty calculator, OFAC + UN sanctions screening — works fully offline from bundled data), `us-govcon` (USAspending federal contract awards, top recipients, agency spending, FPDS contracts, SAM.gov opportunities), `global-clinical` (ClinicalTrials.gov trials and landscape, FDA approvals and recalls, PubMed literature), and `global-patent` (patent search, detail, family, assignee landscape and FTO triage via USPTO ODP / EPO OPS / PatentsView). Every tool cites its source and timestamp; results are informational only, not legal, medical or investment advice.

### 2.3 中文简介（ModelScope / 国内平台用）

> mcphub 是一组 6 个行业数据 MCP Server，通过标准 Streamable HTTP 接入任意大模型客户端（Cursor、Claude Code、Codex 等），统一返回 `{ok, data, source, as_of, warnings}`。包含：中国招投标商机（中国政府采购网公开公告检索/详情/统计/对手画像）、中国 HS 编码与关税测算、全球贸易合规（美国 HTS 查码、301/232 附加税、OFAC+UN 制裁筛查、贸易统计）、美国政府合同（USAspending/FPDS/SAM.gov）、全球临床与药品审批（ClinicalTrials.gov/openFDA/PubMed）、全球专利 FTO 初筛（USPTO/EPO/PatentsView）。结果均为信息参考，不构成法律、医疗或投资建议。

### 2.4 工具清单（有人问时附上）

- `cn-bidding`：`search_bids` `bid_detail` `bid_stats` `competitor_profile`
- `cn-tariff`：`search_hs` `hs_detail` `duty_calc` `trade_stats`
- `trade-compliance`：`hts_lookup` `additional_duties` `duty_calc` `sanctions_screen` `sanctions_refresh` `trade_stats`
- `us-govcon`：`search_awards` `award_count` `top_recipients` `agency_spending` `search_opportunities` `fpds_search`
- `global-clinical`：`search_trials` `trial_detail` `trial_landscape` `drug_approvals` `safety_recalls` `literature_search`
- `global-patent`：`providers_status` `patent_search` `patent_detail` `family_lookup` `assignee_landscape` `fto_screen`

### 2.5 awesome-mcp-servers 的 PR

1. 等 Glama 收录（公开仓库后通常自动索引，可能需要几天）：检查 `https://glama.ai/mcp/servers/UPkZ9bC2K8MEvghe/mcphub` 是否可打开。
2. 在 `README.md` 顶部加 Glama badge（同时满足「PR 必须带回链」的新规）：

```markdown
[![mcphub MCP server](https://glama.ai/mcp/servers/UPkZ9bC2K8MEvghe/mcphub/badges/score.svg)](https://glama.ai/mcp/servers/UPkZ9bC2K8MEvghe/mcphub)
```

3. Fork `punkpeye/awesome-mcp-servers`，在 `### 🔎 Search & Data Extraction`（锚点 `#search`）分类里按字母序插入一行：

```markdown
- [mcphub](https://github.com/UPkZ9bC2K8MEvghe/mcphub) 🐍 ☁️ 🏠 - Six industry-data MCP servers: China tenders, China HS tariffs, US HTS + sanctions screening, US federal contracts, clinical trials & FDA, patent FTO.
```

4. PR 标题：`Add mcphub - six industry-data MCP servers`
   PR 描述里注明：`Glama listing: https://glama.ai/mcp/servers/UPkZ9bC2K8MEvghe/mcphub (badge added to README.md)`。
5. 远程端点也可以另提一条 PR 到 `punkpeye/awesome-remote-mcp-servers`（分类与格式以该仓库 README 为准）。

## 3. 建议提交顺序（同一天完成 1–4）

1. 完成第 0 节的 4 件事（Public 仓库、Render 在线、LICENSE、demo key）
2. **MCP Market**（GitHub repo）
3. **mcpservers.org**（Free 档，约 2 周）
4. **MCP Hunter**（free 名额，远程 URL + demo key 说明）；顺手提交 **mcphunter.com**
5. **ModelScope MCP 广场**
6. 等 Glama 收录后：README 加 badge → **awesome-mcp-servers** PR（+ awesome-remote-mcp-servers）
7. **Smithery 暂缓**（已并入 Arcade，无公开提交入口）

## 4. 提交记录表（填完存到本文件底部或自己的表格）

| 日期 | 平台 | 是否免费档 | 状态 | Listing 链接 | 备注 |
|---|---|---|---|---|---|
| | MCP Market | 免费 | | | |
| | mcpservers.org | Free | | | 预计 2 周 |
| | MCP Hunter | 免费名额 | | | 需可连通端点 |
| | mcphunter.com | 免费 | | | |
| | ModelScope 广场 | 免费 | | | |
| | awesome-mcp-servers | PR | | | 需 Glama 回链 |
| | Smithery | — | 暂缓 | | 并入 Arcade |

## 5. 怎么判断"有效果"

- 观察 2–4 周：GitHub stars/forks、仓库访问、demo key 的调用量（看 Render 日志里各 `/…/mcp` 的请求数）、各 listing 页面带来的点击（有后台就看后台，没有就看 referrer 或搜索「mcphub mcp」排名）。
- 现实预期：这些目录带来的是**长期长尾发现 + 反链**，不是爆发流量；MCP Market / mcpservers.org 有自然搜索流量，awesome-mcp-servers 合并后曝光最持久，ModelScope 面向国内。
- 先别买加急；等有真实用户询价/试用转化，再考虑 $19–39 的 featured。第一优先级其实是：**端点稳定 + demo key 可试用 + README 英文清楚**（Render 免费档休眠会拖慢目录探测，建议保活）。

## 6. 需要你本人操作的部分

以下必须用你的账号，我代不了：GitHub push/提 PR（除非你本机 `gh` 已登录，那我可以帮你跑 `gh pr create`）、Render、各平台表单（要邮箱/验证码）、ModelScope 登录。

把下面 3 个值发我，我可以把 `README.md` / `README.en.md` 的占位符全部替换好，并生成 PR 用的最终文本：

```
GitHub 用户名：
Render 域名（如 mcphub-xxxx.onrender.com）：
公开 demo key：
```
