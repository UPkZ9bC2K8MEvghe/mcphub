# 部署上线指南

目标：把 6 个 MCP Server 以 HTTPS 端点提供给你的用户（他们的 Cursor / Claude Code / Codex / 自研 Agent 里加一条 MCP 配置即可用）。

## 1. 先选交付形态

| 形态 | 适用 | 用户怎么接 |
|---|---|---|
| 本地 stdio | 自己/团队内部开发机 | 客户端配置里写 `command: python -m mcphub.cli serve <name>` |
| 单 Server HTTP（端口 8011–8016） | 只开放某一个方向 | `https://域名:<port>/mcp`（不建议裸端口对公网） |
| **聚合网关（推荐）** | 给外部用户使用 | 一个域名，6 个路径：`https://mcp.example.com/<server>/mcp` |

聚合网关（`mcphub/gateway.py`）把 6 个 Server 挂在同一个进程、同一个端口：

| 路径 | 内容 |
|---|---|
| `GET /healthz` | 健康检查（免鉴权） |
| `GET /` | 网关信息与端点列表（免鉴权） |
| `POST/GET /cn-bidding/mcp` | 招投标 |
| `/cn-tariff/mcp` · `/trade-compliance/mcp` · `/us-govcon/mcp` · `/global-clinical/mcp` · `/global-patent/mcp` | 其余 5 个 |

所有 `/…/mcp` 端点都要求请求头 `x-api-key: <key>` 或 `Authorization: Bearer <key>`（配置了 Key 时）。

## 2. 本地 3 分钟试跑网关

```powershell
pip install -r requirements.txt
cd "D:\F盘（文件）\codex 项目文件\测试"
python -m mcphub.cli gateway --host 127.0.0.1 --port 8080 --api-key "dev-key"
```

另开终端验收（会连接 6 个端点并调用一次 `cn-tariff.hs_detail`）：

```powershell
python scripts/verify_deploy.py http://127.0.0.1:8080 --key dev-key --call 'cn-tariff:hs_detail:{"code":"8517130000"}'
```

## 3. 上线拓扑（推荐）

```
MCP 客户端（Cursor / Claude Code / Codex / Agent）
        │  HTTPS + x-api-key
        ▼
Cloudflare 或 Caddy（TLS、域名）
        │  http://127.0.0.1:8080
        ▼
mcphub gateway（1 个进程，6 个 /<server>/mcp）
        │  出网抓取/查询（带限速、重试、SQLite 缓存）
        ▼
ccgp / 365area / Comtrade / USAspending / ClinicalTrials / openFDA / PubMed / 专利 API
```

只有网关需要对外；`8080` 不要直接暴露公网。缓存卷挂在 `/data`（`MCPHUB_CACHE_DIR=/data`）。

## 4. 方案 A：VPS + Docker Compose + Caddy（推荐，自有域名）

准备：一台 2C2G 起的 Linux VPS（国内用户为主选国内/香港，海外用户选美西/新加坡）、一个解析到该 IP 的域名、Docker + Compose。

```bash
# 1) 上传代码（或 git clone）到服务器
cd /opt/mcphub

# 2) 配置
cp .env.example .env
# 编辑 .env：
#   MCP_API_KEYS=key-user-a,key-user-b
#   MCP_RATE_LIMIT=120            # 每个 key 每分钟请求数（0 不限）
#   MCP_DOMAIN=mcp.example.com
#   SAM_API_KEY=...               # 可选
#   USPTO_API_KEY=...             # 可选（专利真实数据）

# 3) 启动（Caddy 自动申请 Let's Encrypt 证书）
docker compose up -d --build
docker compose logs -f mcphub
```

验收（在本地电脑执行）：

```powershell
python scripts/verify_deploy.py https://mcp.example.com --key key-user-a
```

用户拿到的配置（Cursor 示例，`~/.cursor/mcp.json`）：

```json
{
  "mcpServers": {
    "trade-compliance": {
      "url": "https://mcp.example.com/trade-compliance/mcp",
      "headers": { "x-api-key": "key-user-a" }
    },
    "cn-tariff": {
      "url": "https://mcp.example.com/cn-tariff/mcp",
      "headers": { "x-api-key": "key-user-a" }
    }
  }
}
```

Claude Code：

```bash
claude mcp add --transport http trade-compliance https://mcp.example.com/trade-compliance/mcp --header "x-api-key: key-user-a"
```

Codex CLI（`~/.codex/config.toml`，token 放环境变量避免明文）：

```toml
[mcp_servers.trade-compliance]
url = "https://mcp.example.com/trade-compliance/mcp"
bearer_token_env_var = "MCPHUB_TOKEN"
```

> Claude Desktop 的自定义 Connector 是否支持自定义 header 随版本/套餐变化；不支持时用 Claude Code、Cursor、Codex，或改用本机 stdio 方式。ChatGPT Connector 需要 OAuth/无鉴权，目前不适合直接接这套 `x-api-key`（可前置 Cloudflare Access 或 OAuth 代理）。

## 5. 方案 B：Cloudflare Tunnel（免费，无公网 IP）

适合：没有公网 IP、家里/公司机器常开、想先免费内测。详见 [CLOUDFLARE.md](./CLOUDFLARE.md)。

```powershell
# 临时地址（免账号）
docker compose --profile quick up -d
docker compose logs -f quick-tunnel       # 找 https://xxx.trycloudflare.com

# 或自有域名 + 命名隧道
# .env 里设置 CLOUDFLARE_TUNNEL_TOKEN=...
docker compose --profile tunnel up -d
```

### 方案 B2：什么都不装、不注册账号的临时公网地址

只想马上有个 HTTPS 地址试效果（不需要 cloudflared、不需要任何账号）：

```powershell
python scripts/demo_tunnel.py          # 启动网关 + SSH 反向隧道（serveo.net），打印公网地址与 key
python scripts/demo_tunnel.py --stop   # 停止
```

地址形如 `https://<随机串>.serveousercontent.com`，写入 `~/.mcphub/demo/url.txt`，key 写入 `~/.mcphub/demo/key.txt`。
注意：地址每次重启会变、依赖本机开着且进程存活，只适合演示/内测；正式长期使用请用 Render、VPS 或云服务器。

## 6. 方案 C：不装 Docker，systemd + Caddy

```bash
sudo useradd -r -m -d /opt/mcphub mcphub
sudo rsync -a ./ /opt/mcphub/
cd /opt/mcphub
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sudo mkdir -p /etc/mcphub && sudo cp .env.example /etc/mcphub.env   # 按需编辑
sudo cp deploy/mcphub.service /etc/systemd/system/mcphub.service
sudo systemctl daemon-reload && sudo systemctl enable --now mcphub
sudo systemctl status mcphub
```

Caddy（`/etc/caddy/Caddyfile`）：

```
mcp.example.com {
    encode gzip
    reverse_proxy 127.0.0.1:8080
}
```

Nginx 用户注意：必须关闭缓冲并放宽超时，否则 SSE 流式响应会卡住：

```nginx
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_read_timeout 300s;
}
```

## 7. 方案 D：容器平台 / Serverless

- 通用要求：平台支持 **Docker 镜像 + HTTP 长连接/SSE 流式响应 + 自定义端口**；提供 `GET /healthz` 作为探针；持续流量建议最少 1 个常驻实例（避免冷启动影响 MCP 握手）。
- **多副本/缩到 0 的注意**：MCP streamable-http 默认有内存会话；多副本或频繁重启时请设环境变量 `MCP_STATELESS=true`（配合 `MCP_JSON_RESPONSE=true` 更稳），让每次请求独立完成。单副本单 worker 是默认推荐；不要 `uvicorn --workers >1`，除非已开启 stateless。
- **SQLite 缓存**：平台本地盘非持久时缓存每次重建（不影响功能，只是首次慢）；要保留就挂持久卷到 `/data`。
- **端口**：镜像默认监听 `8080`；网关端口优先级为 `--port` > `MCP_PORT` > 平台注入的 `PORT` > `8080`，`docker compose` 已显式设置 `MCP_PORT=8080`。云平台注入 `PORT` 时无需改启动命令。
- **不要**用纯函数计算（无流式响应/强超时）的平台。

### 7.1 Render 免费档（没有域名时的固定地址）

仓库自带 `render.yaml`，无需自有域名即可拿到固定 HTTPS 子域名 `https://<name>.onrender.com`。
**完整图文步骤（含 GitHub 推送、填 Key、验收、日常维护、排错）见 [RENDER.md](./RENDER.md)**，简要流程：

1. 代码推到 GitHub（`.gitignore` 已忽略 `.env`）。
2. Render 控制台 → New → Blueprint → 选仓库，Render 自动读取 `render.yaml`。
3. 填 `MCP_API_KEYS`（必填，否则网关不鉴权），点 Deploy。
4. 得到 `https://<name>.onrender.com`，验收：
   `python scripts/verify_deploy.py https://<name>.onrender.com --key KEY`

注意：

- 免费档 15 分钟无流量会休眠，冷启动约 30–60 秒；把 MCP 客户端超时调大一些。
- 512MB 内存；实测网关空闲约 70MB，加载 HTS + 制裁名单后约 120MB，够用。
- `render.yaml` 已设 `MCP_STATELESS=true`、`MCP_JSON_RESPONSE=true`、`MCP_RATE_LIMIT=120`，休眠重启后请求仍可正常处理。
- 出口在海外，`cn-bidding` / `cn-tariff` 抓取国内站点可能偏慢或被限流；其余 4 个 Server 更合适。

### 7.2 其它平台

- **Google Cloud Run**：免费额度内可用，需绑卡；默认域名 `https://<service>-<hash>.<region>.run.app`；建议 `min-instances=1` 或接受冷启动；设置 `MCP_STATELESS=true` + `MCP_JSON_RESPONSE=true`。
- **Hugging Face Spaces / Railway / Fly.io** 等：选 Docker 部署；注意各家免费额度与休眠策略（以官网为准）。
- 有公网 IP 的免费机器（Oracle Always Free 等）+ 免费二级域名（DuckDNS / sslip.io）+ Caddy：可得到免费 HTTPS，详见 [CLOUDFLARE.md](./CLOUDFLARE.md) 的 2.4 节。

## 8. 鉴权、限流与用户管理

| 变量 / 参数 | 作用 |
|---|---|
| `MCP_API_KEYS` | 逗号分隔的多个 Key，如 `key-a,key-b` |
| `MCP_API_KEY` | 单个 Key（兼容旧用法），与上者合并 |
| `--api-key`（网关/单 server） | 启动参数追加一个 Key |
| `MCP_RATE_LIMIT` / `--rate-limit` | 每个 Key 每分钟最多请求数（0 不限）；超出返回 429 + `Retry-After` |
| `MCP_STATELESS=true` | 关闭服务端会话（多副本/无状态部署用） |
| `MCP_JSON_RESPONSE=true` | 工具结果用 JSON 而不是 SSE 返回（部分网关/代理更友好） |
| `MCP_ALLOWED_HOSTS` | 可选：逗号分隔的允许 Host。默认关闭 FastMCP 的 Host 校验（否则放在域名/反代后会返回 `421 Invalid Host header`） |

当前实现是**共享密钥列表**，没有账号体系：

- 小范围内测：每人发一个 Key 写进 `MCP_API_KEYS`，改完重启容器；或先共用一个 Key + 限流。
- 面向陌生用户收费：需要再加"用户/Key 表 + 额度 + 支付"。两种最省事的路线：
  1. **Stripe 订阅/预付费**：用户付款 → 你发 Key（可先用脚本/低代码表维护）→ 到期失效。接入顺序：先收钱再发 Key，支付侧不用改造 MCP 服务。
  2. **x402 按次付费**（HTTP 402 + USDC）：适合 `trade-compliance`、`us-govcon` 这类按次调用的数据工具；需在网关前加一层支付校验（可用 Cloudflare x402 方案或自建中间件），当前仓库尚未实现，属于下一步。
- 限流是**进程内内存**：重启清零、多副本不共享。公网正式使用建议再套一层 Cloudflare WAF/限流或 API 网关（APISIX/Kong）。

## 9. 日常运维

**健康检查与验收**

```bash
curl -s https://mcp.example.com/healthz
python scripts/verify_deploy.py https://mcp.example.com --key KEY
```

**日志**：`docker compose logs -f mcphub`（uvicorn 访问日志 + MCP 请求日志）。

**数据更新**

```bash
# 制裁名单刷新（约 1–3 分钟，建议 cron / cron 容器内执行，不要走公网代理）
docker compose exec mcphub python -m mcphub.cli call trade-compliance sanctions_refresh

# 重建随包数据（HTS / Chapter 99 / 制裁 / 中国 HS 种子 / 示例专利）
docker compose exec mcphub python scripts/build_data.py
```

建议 cron（宿主机，每周一次）：

```cron
0 4 * * 0 cd /opt/mcphub && docker compose exec -T mcphub python scripts/build_data.py >> /var/log/mcphub-data.log 2>&1
```

**升级发布**

```bash
git pull            # 或上传新代码
docker compose up -d --build
python scripts/verify_deploy.py https://mcp.example.com --key KEY
```

**回滚**：镜像打 tag（如 `mcphub:2026-12-26`），回滚时 `docker compose` 指定旧 tag。

**监控**：可以用任意免费 uptime 监控盯 `https://mcp.example.com/healthz`（返回 200 即活着）；MCP 端点的业务可用性用 `verify_deploy.py` 定时跑。

## 10. 安全清单（上线前逐项确认）

- [ ] 只暴露 443（Caddy/Tunnel），`8080` 仅内网/本机可达
- [ ] `MCP_API_KEYS` 已设置且不是示例值；`.env` 未提交到仓库（`.gitignore` 建议加 `.env`）
- [ ] 已设置 `MCP_RATE_LIMIT`（建议 60–300/分钟/Key）
- [ ] HTTPS 证书有效（Caddy 自动 / Cloudflare 提供）
- [ ] 容器以非 root 运行（Dockerfile 已用 uid 10001）
- [ ] 服务器防火墙只开 22/80/443
- [ ] 知道 `/healthz`、`/` 是公开的（不含敏感数据）
- [ ] 了解工具结果可能含个人信息（招投标联系人等），对外展示遵守 `docs/COMPLIANCE.md`
- [ ] 定期更新依赖镜像：`docker compose pull && docker compose up -d --build`

## 11. 成本与选型

| 场景 | 推荐 | 大致成本 |
|---|---|---|
| 自己/小圈子用 | 本机 stdio 或 本机网关 + Cloudflare quick tunnel | ¥0 |
| 免费内测、有常开电脑 | 旧电脑/家用机 + Cloudflare Tunnel + 自有域名 | 域名约 ¥30–80/年 |
| 正式对外（国内用户为主） | 国内轻量 VPS + Caddy（备案域名） | ¥30–60/月 |
| 正式对外（海外用户） | 美西/新加坡 VPS + Caddy，或 Cloud Run（stateless） | $5–10/月 |
| 只想试 Serverless | Cloud Run 免费额度 / Render Free | ¥0（有冷启动） |

网络提醒：ccgp/365area 在国内访问最稳；USAspending/SAM/EPO 从国内访问偶有 TLS 抖动。如果两类用户都多，可以把 `cn-bidding`、`cn-tariff` 放国内节点，其余放海外节点（同一套代码分别启动子集即可，或各起一个网关）。

## 12. 验收输出长什么样

`scripts/verify_deploy.py` 的 PASS 输出示例：

```
[health] 200 {"ok":true,"service":"mcphub",...}
[auth] no-key -> 401（应为 401）
[mcp] cn-bidding       tools= 4  search_bids, bid_detail, bid_stats, competitor_profile
[mcp] cn-tariff        tools= 4  search_hs, hs_detail, duty_calc, trade_stats
[mcp] trade-compliance tools= 6  hts_lookup, additional_duties, duty_calc, sanctions_screen…
[mcp] us-govcon        tools= 6  search_awards, award_count, top_recipients, agency_spending…
[mcp] global-clinical  tools= 6  search_trials, trial_detail, trial_landscape, drug_approvals…
[mcp] global-patent    tools= 6  providers_status, patent_search, patent_detail, family_lookup…
RESULT: PASS
```
