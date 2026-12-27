# 部署到 Cloudflare（免费方案说明）

> **2026-12-27 更新：Workers 重写版已经上线。**
>
> - 地址：`https://mcphub.yunqi-studyroom-9f3a.workers.dev/mcp`
> - 代码：`workers/`（TypeScript，轻量手写 MCP JSON-RPC，避免把 Python SDK 塞进 Worker）
> - 数据：HTS 29,861 条、制裁名单 7,250 条已导入 Cloudflare D1；小体积种子 JSON 随包
> - 端点：`/mcp` 聚合 32 个工具；6 个 `/<server>/mcp` 独立端点
> - 海外公网验收：`.github/workflows/verify-cloudflare.yml`；官方 Registry 发布：`.github/workflows/publish-registry.yml`
>
> 下面保留最初的技术评估与 Tunnel 方案，作为背景参考。现阶段首选直接使用已上线的 Workers 版；需要完整 Python 功能或自定义 API Key 时再用 Tunnel / Render / VPS。

结论先说：

- **把本仓库的 Python 代码原样免费跑在 Cloudflare Workers 上：不行。**
- **Cloudflare Tunnel 免费把本机的网关暴露成 HTTPS 公网地址：可以，零改动，最推荐。**
- **在 Workers 上用 TypeScript 重写一版轻量 MCP：可行，但那是另一个项目，且免费版只适合轻量工具。**
- **Cloudflare Containers（直接跑本仓库镜像）：可以，但需要 Workers Paid（约 $5/月），不是免费。**

> 额度与限制以 Cloudflare 官网当前说明为准，下文为 2026-12 时的状态。

## 1. 为什么 Workers 免费版跑不了现有代码

| 原因 | 具体说明 |
|---|---|
| Python 运行时是 Pyodide(WASM) | Workers 的 Python 支持仍在演进，只能跑 Pyodide 兼容的包；`mcp` SDK 依赖 pydantic-core(Rust)、anyio、httpx、starlette 等，能否完整跑通没有保证，且不支持任意 native 扩展 |
| 我们依赖本地磁盘缓存 | `store.py` 用 SQLite 文件 + WAL 做 HTTP 缓存；Workers 没有持久本地盘，要改写成 KV / D1 / R2 |
| 免费版 CPU 限额 | 免费 Workers 每请求 10ms CPU、128MB 内存、50 个子请求；解析 29,861 行 HTS、7,250 条制裁名单、政府采购 HTML 列表页都远超 10ms |
| 长任务 | `sanctions_refresh` 需 1–3 分钟；招投标多页抓取也是秒级到十几秒；免费 Workers 不适合 |
| 出网行为未知 | Workers 的 fetch 可访问公网，但 ccgp.gov.cn / 365area 对 Cloudflare 出口 IP 是否限流未验证（很可能不稳定） |

另外免费版 Workers 是 100,000 请求/天——单看 MCP 调用量是够的，卡点在 CPU 与运行时，不在请求数。

## 2. 推荐：Cloudflare Tunnel（免费，零改动）

架构：`MCP 客户端 → https://mcp.你的域名 → Cloudflare 边缘 → cloudflared 隧道 → 本机/服务器上的 mcphub 网关(8080)`。
本机不需要公网 IP、不需要开端口，HTTPS 由 Cloudflare 提供。

### 2.1 方式 A：临时地址（免账号、免域名，10 秒）

```powershell
# 本机先起网关
python -m mcphub.cli gateway --host 127.0.0.1 --port 8080 --api-key "你的key"

# 另开一个终端（需安装 cloudflared：winget install Cloudflare.cloudflared）
cloudflared tunnel --url http://127.0.0.1:8080
```

输出里会有 `https://xxxx.trycloudflare.com`，用户端点即：

```
https://xxxx.trycloudflare.com/cn-tariff/mcp
```

配合 Docker Compose（仓库已内置 profile）：

```powershell
docker compose --profile quick up -d
docker compose logs -f quick-tunnel   # 找 trycloudflare.com 地址
```

限制：重启后地址会变，只适合内测/演示。

### 2.2 方式 B：自有域名（免费，需要域名托管在 Cloudflare）

1. 域名接入 Cloudflare（Free 计划即可）。
2. 在 Cloudflare 控制台 → Zero Trust → Networks → Tunnels → Create tunnel，选 `cloudflared`，复制 **token**。
3. 在 Public Hostname 里配：Subdomain `mcp`，Domain 你的域名，Service `http://mcphub:8080`（compose 内用服务名；本机安装的 cloudflared 用 `http://127.0.0.1:8080`）。
4. 本机用 compose 起隧道：

```powershell
# .env 里加：CLOUDFLARE_TUNNEL_TOKEN=xxxx
docker compose up -d mcphub
docker compose --profile tunnel up -d
```

或者手工安装 cloudflared 服务（Windows 管理员 PowerShell）：

```powershell
cloudflared service install <TUNNEL_TOKEN>
```

5. 验收：`python scripts/verify_deploy.py https://mcp.你的域名 --key 你的key`

注意点：

- Cloudflare 代理对单个 HTTP 请求有约 100 秒的源站响应上限（524）。常规工具都是秒级，没问题；`sanctions_refresh`（1–3 分钟）不要在公网调，进容器/服务器内部执行：
  `docker compose exec mcphub python -m mcphub.cli call trade-compliance sanctions_refresh`
- MCP 的 `text/event-stream` 流式响应可以正常穿过 Cloudflare。
- Cloudflare 的 WAF/机器人防护默认不会拦普通 POST；如遇到 403，可在 Security 里给该域名放行（或只对 `/healthz` 放行）。

### 2.3 给 Tunnel 加一层登录保护（可选，免费）

Cloudflare Zero Trust 的 **Access** 免费档（50 用户内）可以在 Tunnel 前面加一层校验：

- 浏览器/交互式：Email OTP（但多数 MCP 客户端不方便走浏览器登录）。
- 无头客户端：建 **Service Token**，客户端请求加两个头 `CF-Access-Client-Id` / `CF-Access-Client-Secret`（Cursor/Claude Code/Codex 都支持自定义 header）。这样等于双保险：CF Access + 我们自己的 `x-api-key`。

### 2.4 没有自有域名时的免费做法（按推荐排序）

**做法 1：Cloudflare quick tunnel（零账号、零域名，今天就能用）**

```powershell
cloudflared tunnel --url http://127.0.0.1:8080
# 或 Docker：
docker compose --profile quick up -d
docker compose logs -f quick-tunnel
```

拿到 `https://<随机名>.trycloudflare.com`，用户端点就是 `https://<随机名>.trycloudflare.com/<server>/mcp`。

- 优点：免费、无需注册、零改动；缺点：每次重启/换机 URL 会变（进程常驻则不变），只适合内测/演示。
- 没有 SLA，Cloudflare 可随时调整 quick tunnel 策略。

**做法 2：Render 免费档（固定子域名，无需域名）**

仓库已带 `render.yaml`：推送 GitHub → Render 控制台 New → Blueprint → 选仓库 → 填 `MCP_API_KEYS` → Deploy，得到固定地址 `https://<name>.onrender.com`。

- 免费档 512MB 内存（实测网关 70–120MB，够用）；15 分钟无流量会休眠，冷启动约 30–60 秒。
- `render.yaml` 已设 `MCP_STATELESS=true`、`MCP_JSON_RESPONSE=true`，休眠重启后请求仍可用。
- 出口在海外：`cn-bidding` / `cn-tariff` 抓国内站点可能慢或被限流；`trade-compliance`（随包数据）、`global-clinical`、`us-govcon`、`global-patent` 更适合。

**做法 3：其它自带免费子域名的平台**

- **Google Cloud Run**：默认域名 `https://<service>-<hash>.<region>.run.app`，有免费额度但需绑卡；设 `MCP_STATELESS=true`、`MCP_JSON_RESPONSE=true`（网关已支持平台注入的 `PORT`）。
- **Hugging Face Spaces**：`https://<user>-<space>.hf.space`，免费 CPU Docker；国内访问受限，适合 demo。
- **有公网 IP 的免费机器**（如 Oracle Always Free）：用免费二级域名 **DuckDNS**（`xxx.duckdns.org`）或 **sslip.io**（`1-2-3-4.sslip.io`）指向 IP，再用 Caddy 自动申请 Let's Encrypt 证书，等效于"免费域名 + HTTPS"。

**做法 4：想要 Cloudflare 上的固定地址**

Workers 重写版可以获得免费子域名 `https://<name>.<account>.workers.dev`，但前面已说明这不是部署本仓库，而是 TypeScript 重写项目。

**建议**：内测用 quick tunnel；想要固定地址又暂时不买域名 → Render 免费档（`render.yaml`）。等有真实付费用户，再花 ¥20–60/年买个域名接 Cloudflare Tunnel 或继续留在 Render 付费档。

## 3. 如果一定要"全托管、无机器"：Workers 重写（TypeScript）

可行，但不是部署这个仓库，而是重写：

| 现有 Server | 能否搬上 Workers 免费版 | 说明 |
|---|---|---|
| `trade-compliance`（HTS 查码 / 附加税 / 关税计算 / 制裁筛查） | 适合 | 数据静态，可从 R2 或打包进 Worker 读；纯计算，注意 CPU 时间要用后缀索引/二分而不是全表扫描 |
| `cn-tariff`（HS 详情 + 税费计算） | 部分适合 | 计算可搬；365area 在线抓取放 Worker 里要先验证对方是否封 Cloudflare 出口 |
| `global-clinical`（ClinicalTrials / openFDA / PubMed） | 大概率可以 | 纯转发 + 少量聚合；注意子请求数上限与 10ms CPU |
| `us-govcon`（USAspending / FPDS / SAM） | 大概率可以 | 纯转发；同样验证出口访问是否稳定 |
| `cn-bidding`（招投标多页抓取 + HTML 解析） | 不适合免费版 | 抓取页数多、解析重，CPU 超 10ms 概率高，也怕被源站封 |
| `global-patent`（真实数据） | 不适合免费版 | 依赖专利 API Key 与较大数据；本地 FTS 索引放不进 128MB Worker |

落地要点（若要做）：

- 用 Cloudflare 官方 MCP 模板/`agents` SDK（TypeScript）按 `/cn-tariff/mcp` 等路径建 6 个端点，走 streamable HTTP。
- 数据放 **R2**（免费 10GB、出网免费）或打进 Worker；缓存用 **KV**（免费 100k 读/天）或 **D1**。
- 定时更新（Cron Triggers）下载 HTS/制裁名单写进 R2。
- 免费版 CPU 10ms 需要实测；不够就升 Workers Paid（$5/月，30s CPU）。
- 这个方向本质是**再写一个 TypeScript 项目**，与本仓库共用同一批数据源与工具语义。

## 4. 常见误区

- **"用 Workers 的 Python 支持直接 `pip install mcp` 就行"**：不行，Pyodide 包兼容性和无 `sqlite3` 是硬伤，且 CPU 限额照旧。
- **"Cloudflare Pages 能跑 FastAPI/uvicorn"**：不能，Pages 只托管静态资源与 Pages Functions（Workers 运行时）。
- **"Cloudflare Containers 免费"**：目前需要 Workers Paid 计划，不免费。
- **"Tunnel 免费但机器也要钱"**：对，Tunnel 只解决公网入口与 HTTPS；后端仍需一台开着的机器（自己的电脑、旧笔记本、或免费云主机）。

## 5. 没有常驻机器时的免费后端选择（非 CF，供参考）

| 选项 | 是否真免费 | 注意 |
|---|---|---|
| Oracle Cloud Always Free | 长期免费（ARM 最高 4 OCPU/24GB） | 需信用卡验证，热门区域可能开不出来；国内访问其部分区域不稳 |
| Google Cloud Run 免费额度 | 每月有免费额度 | 需绑卡；缩到 0 有冷启动；多副本需设 `MCP_STATELESS=true` |
| Render Free Web Service | 免费 | 512MB，15 分钟无流量休眠，冷启动几十秒；Docker 部署 |
| Hugging Face Spaces | 免费 CPU 档 | 支持 Docker；适合 demo，国内访问受限 |
| 国内轻量服务器 | 约 ¥30–60/月 | 访问 ccgp/365area 最稳；公网域名需备案 |

推荐组合：**后端放一台常开机器（家用电脑/旧笔记本/Oracle 免费机）→ 用 Cloudflare Tunnel 暴露（免费域名 HTTPS + 可选 Access）→ 用 `MCP_API_KEYS` 做用户鉴权与限流**。这样今天就能上线内测，零费用。
