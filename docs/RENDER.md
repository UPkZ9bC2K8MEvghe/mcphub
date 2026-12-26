# Render 免费部署：从零到固定 HTTPS 地址（无需域名）

目标：不用买域名、不用服务器，把 `mcphub` 网关部署到 Render 免费档，得到固定地址
`https://<服务名>.onrender.com`，6 个 MCP 端点即：

```
https://<服务名>.onrender.com/cn-bidding/mcp
https://<服务名>.onrender.com/cn-tariff/mcp
https://<服务名>.onrender.com/trade-compliance/mcp
https://<服务名>.onrender.com/us-govcon/mcp
https://<服务名>.onrender.com/global-clinical/mcp
https://<服务名>.onrender.com/global-patent/mcp
```

全程只需要：GitHub 账号 + Render 账号（用 GitHub 登录即可）+ 本机 Git。
仓库根目录已带 `render.yaml`，Render 会自动读取，不需要在网页上逐项填配置。

## 第 0 步：确认本机有 Git

```powershell
git --version
```

没有就安装 Git for Windows（https://git-scm.com/download/win）。首次使用先配置身份（只需一次）：

```powershell
git config --global user.name "你的名字"
git config --global user.email "你的邮箱"
```

## 第 1 步：把代码推到 GitHub（约 3 分钟）

1. 打开 https://github.com/new 新建仓库：
   - Repository name：`mcphub`
   - 可见性：**Private**（推荐）或 Public 均可
   - **不要**勾选 "Add a README file"、".gitignore"、"license"（保持空仓库，避免和本地文件冲突）
   - 点 Create repository
2. 在本机项目目录执行（把 URL 里的用户名换成你的）：

```powershell
cd "D:\F盘（文件）\codex 项目文件\测试"
git init
git add .
git commit -m "mcphub: 6 个行业数据 MCP Server + 网关 + 部署配置"
git branch -M main
git remote add origin https://github.com/<你的用户名>/mcphub.git
git push -u origin main
```

说明：

- `.gitignore` 已忽略 `.env`、缓存、`__pycache__`，**真实 API Key 不会进仓库**；如果需要环境变量，只在 Render 控制台里填。
- `mcphub/data/` 下的离线数据（HTS、制裁名单、中国 HS 种子、示例专利等，共约 1.3MB）会被一起提交，这是必须的，建议确认 `git status` 里有 `mcphub/data/`。
- 如果 `git push` 连不上 github.com：检查代理/网络；`github.xyz`（bgithub.xyz）镜像只适合浏览网页，不保证能 push，push 请走 github.com 或 GitHub Desktop。

## 第 2 步：生成一个 API Key

给用户用的访问密钥，自己生成一个随机串（不要用 `123456` 这种）：

```powershell
python -c "import secrets; print('mcp_' + secrets.token_urlsafe(24))"
```

记下输出，例如 `mcp_AbCdEf...`，第 4 步要填进 Render。

## 第 3 步：注册 Render 并连接 GitHub

1. 打开 https://render.com → 点 **Get Started** → 用 **GitHub** 账号登录/注册（免费，一般无需绑卡）。
2. 首次进入 Dashboard 会提示连接 GitHub：点 **Connect account**，在 GitHub 授权页选择：
   - 授权范围选 **Only select repositories** → 选 `mcphub`（最小权限）
   - 点 Install & Authorize
3. 回到 Render Dashboard。

## 第 4 步：用 Blueprint 一键创建（核心步骤）

1. 右上角点 **New +** → 选 **Blueprint**。
2. 在仓库列表里选 `mcphub` → 点 **Connect**。
3. Render 读取仓库根目录的 `render.yaml`，页面会显示：
   - Blueprint 名称：`mcphub`
   - 服务：`mcphub`（类型 Web Service / Runtime **Docker** / Plan **Free** / Health Check Path `/healthz`）
   - 环境变量：`MCP_RATE_LIMIT=120`、`MCP_STATELESS=true`、`MCP_JSON_RESPONSE=true` 已由 `render.yaml` 填好
   - `MCP_API_KEYS` 显示为**待填输入框**（因为 `sync: false`）
4. 在 `MCP_API_KEYS` 输入框里粘贴第 2 步生成的 Key（支持多个，用英文逗号分隔，如 `keyA,keyB`）。
   - 可选：还想现在填 `SAM_API_KEY`、`USPTO_API_KEY` 等，也可以在创建后到服务的 Environment 页再加（见第 7 步）。
5. 点 **Apply Blueprint**（部分界面显示 **Deploy Blueprint**）。
6. 等待构建：Render 会按 `Dockerfile` 构建镜像（`pip install` + 拷贝代码与数据），通常 **2–5 分钟**。
   状态变化：`Build in progress` → `Deploy in progress` → **Live**（绿色）。

如果构建失败：点开服务 → **Logs** 看 Build 日志（常见原因：GitHub 仓库没有完整包含 `Dockerfile` / `mcphub/` / `requirements.txt`，或 `render.yaml` 不在仓库根目录）。

## 第 5 步：拿到地址并验收

服务页顶部会显示访问地址，形如：

```
https://mcphub-xxxx.onrender.com
```

（`mcphub` 后可能带随机后缀，以页面显示为准；地址固定，不会每次重启变化。）

验收三步：

1. 浏览器打开 `https://mcphub-xxxx.onrender.com/healthz` → 应看到
   `{"ok":true,"service":"mcphub","version":"0.1.0","servers":[...]}`。
   （第一次访问在休眠后需要 30–60 秒冷启动，耐心等一下。）
2. 浏览器打开 `https://mcphub-xxxx.onrender.com/` → 应列出 6 个 Server 及各自端点 `/…/mcp`。
3. 在本机项目目录运行验收脚本（会检查 401、6 个端点工具数，并真实调用一次 `hs_detail`）：

```powershell
python scripts/verify_deploy.py https://mcphub-xxxx.onrender.com --key mcp_你的key
```

看到 `RESULT: PASS` 即上线成功。

## 第 6 步：发给用户使用

Cursor（`~/.cursor/mcp.json` 或项目 `.cursor/mcp.json`）：

```json
{
  "mcpServers": {
    "trade-compliance": {
      "url": "https://mcphub-xxxx.onrender.com/trade-compliance/mcp",
      "headers": { "x-api-key": "mcp_你的key" }
    },
    "cn-tariff": {
      "url": "https://mcphub-xxxx.onrender.com/cn-tariff/mcp",
      "headers": { "x-api-key": "mcp_你的key" }
    }
  }
}
```

Claude Code：

```bash
claude mcp add --transport http trade-compliance https://mcphub-xxxx.onrender.com/trade-compliance/mcp --header "x-api-key: mcp_你的key"
```

Codex CLI（`~/.codex/config.toml`，Key 放环境变量 `MCPHUB_TOKEN`）：

```toml
[mcp_servers.trade-compliance]
url = "https://mcphub-xxxx.onrender.com/trade-compliance/mcp"
bearer_token_env_var = "MCPHUB_TOKEN"
```

6 个 Server 的名单：`cn-bidding`、`cn-tariff`、`trade-compliance`、`us-govcon`、`global-clinical`、`global-patent`，想接哪个就复制一段改路径。

## 第 7 步：之后的日常操作

| 想做什么 | 怎么做 |
|---|---|
| 改代码/更新数据 | 本地改完 `git add . && git commit -m "..." && git push`，Render 默认自动重新部署 |
| 加/改 API Key | 服务页 → **Environment** → 编辑 `MCP_API_KEYS` → **Save Changes** → 自动重新部署生效 |
| 加 SAM/专利 Key | 服务页 → **Environment** → Add Environment Variable（`SAM_API_KEY` / `USPTO_API_KEY` / `EPO_OPS_KEY` / `EPO_OPS_SECRET` / `PATENTSVIEW_API_KEY`）→ Save |
| 看日志排错 | 服务页 → **Logs**（选 Build 或 Runtime） |
| 手动重启 | 服务页右上角 **Manual Deploy** → **Deploy latest commit** 或 **Clear build cache & deploy** |
| 改实例规格 | 免费档固定 Free；升级在 **Settings → Instance Type** |
| 删除服务 | **Settings → Delete Web Service**（免费档不收费） |

## 免费档注意事项（重要）

- **休眠**：15 分钟无请求会休眠，下一次请求冷启动约 30–60 秒（MCP 客户端把超时设大，或接受第一次慢）。
- **保活（可选）**：用免费定时服务（如 cron-job.org）每 10 分钟 GET 一次 `https://mcphub-xxxx.onrender.com/healthz`。该路径免鉴权，正好可以当探针。Render 免费档每月 750 实例小时，单个服务整月常驻约 744 小时，刚好在额度内（以 Render 官网当前政策为准）。
- **资源**：512MB 内存 / 0.1 CPU。实测网关空闲约 70MB，加载 HTS + 制裁名单后约 120MB，够用；CPU 偏弱，`sanctions_refresh`（1–3 分钟、下载大文件）不建议在免费档触发，可在本地跑完再提交数据文件，或升级付费档。
- **出口在海外**：`trade-compliance`（随包数据）、`global-clinical`、`us-govcon`、`global-patent` 最合适；`cn-bidding` / `cn-tariff` 抓取 ccgp、365area 可能偏慢或偶发失败（代码会返回 `ok:false`，不会崩）。
- **休眠不影响数据**：镜像里带离线数据；SQLite 缓存是临时的，每次重启清空，只是首次查询慢一点。
- **安全**：`MCP_API_KEYS` 必须是随机长串；泄露后到 Environment 里换掉再 Save；`.env` 永远不要提交。

## 不想用 Blueprint 时的手动创建（备用）

如果 Dashboard 里没看到 Blueprint 入口：

1. **New +** → **Web Service** → Connect 仓库 `mcphub`。
2. Name 填 `mcphub`；Region 可选 Singapore（更贴近国内数据源）；Runtime 会自动识别为 **Docker**（Dockerfile 路径 `./Dockerfile`）。
3. Instance Type 选 **Free**。
4. Health Check Path 填 `/healthz`。
5. Environment Variables 添加：
   - `MCP_API_KEYS` = 你的 key（多个用逗号分隔）
   - `MCP_RATE_LIMIT` = `120`
   - `MCP_STATELESS` = `true`
   - `MCP_JSON_RESPONSE` = `true`
6. 点 **Create Web Service**，等 Live 后按第 5 步验收。

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| 首次打开很慢、超时 | 免费档冷启动，等 30–60 秒重试；客户端超时调到 120 秒 |
| `/healthz` 正常，但 MCP 端点 401 | 请求头没带 `x-api-key` 或值不对（注意是 `MCP_API_KEYS` 里配置的值） |
| 部署后 502 / 一直 Deploy failed | 看 Logs；确认仓库完整（`Dockerfile`、`render.yaml`、`mcphub/`、`requirements.txt` 都在根目录）；服务监听 `$PORT`（本项目已自动适配） |
| 构建失败 `pip install` 超时 | Render 构建机网络抖动，手动 Deploy latest commit 重试一次 |
| `cn-bidding` / `cn-tariff` 报错或超时 | 海外出口访问国内站点不稳定；其余 4 个 Server 不受影响 |
| 想让所有 6 个都稳 | 把 `cn-bidding`、`cn-tariff` 单独用国内机器 + Cloudflare Tunnel（参考 `docs/CLOUDFLARE.md`），其余留 Render |
