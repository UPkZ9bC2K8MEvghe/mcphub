# 数据源清单（DATA_SOURCES）

本文件记录每个 Server 用到的数据端点、鉴权方式、许可/使用限制与实测状态（最后核对：2026-12，本机上海网络环境）。

## 1. `cn-bidding` — 中国政府采购网

| 项 | 内容 |
|---|---|
| 站点 | `http://www.ccgp.gov.cn/` |
| 端点 | 公开列表页（中央/地方 × 公开招标/中标/询价/更正），如 `http://www.ccgp.gov.cn/cggg/zygg/gkzb/`、`.../dfgg/gkzb/`、`.../zbgg/`、`.../xqgg/`、`.../gzgg/` |
| 鉴权 | 无 |
| 抓取方式 | 只扫列表页 + 详情页，**不使用**站内搜索接口（该接口对机房 IP 频繁触发"频繁访问"限制） |
| 频率控制 | 按 host 限速（默认 0.8s/请求）+ 重试退避；列表缓存 10 分钟，详情缓存 7 天 |
| 字段 | 公告标题/链接/日期/地区；详情页概要表：采购单位、行政区域、总中标金额、代理机构、中标供应商与金额、正文摘要 |
| 许可/注意 | 政府公开信息；页面版权归原站，仅做信息索引与摘要，保留原文链接；高频抓取会被限流，生产环境建议控制 `pages` 并优先缓存 |
| 实测 | 列表扫描 + 详情解析可用 |

## 2. `cn-tariff` — 中国 HS / 关税 / 进出口

| 子源 | 端点 | 鉴权 | 说明 |
|---|---|---|---|
| 365area 税则 | `https://www.365area.com/hscode/detail/{code}`、关键词页 `https://www.365area.com/hscode/key/{q}`（GET） | 无 | 第三方整理页，字段含最惠国/普通/暂定税率、增值税、消费税、监管条件、申报要素；缓存 7 天；在线失败回退本地种子 `mcphub/data/cn_hs_seed.json`（29 个热门码） |
| UN Comtrade 预览 | `https://comtradeapi.un.org/public/v1/preview/C/A/HS` | 无（public preview） | 年度 HS 6 位进出口额；国别码用随包 `mcphub/data/comtrade_partners.json`（310 个）解析，`USA=842`、`WLD=0` 等 |

许可/注意：税率为第三方整理，**以海关总署/国务院关税税则委员会官方发布为准**；365area 页面可能改版，解析器需随版更新；Comtrade 公共预览接口有速率与年度覆盖限制。

## 3. `trade-compliance` — 贸易合规（随包 + 在线刷新）

| 数据集 | 文件 | 大小/条数 | 来源 | 更新方式 |
|---|---|---|---|---|
| 美国 HTS 全量 | `mcphub/data/us_hts.jsonl.gz` | 约 871KB / 29,861 行（4/6/8/10 位，含 general/special/column2） | checkdutyrates/us-tariff-data `data/hts.csv`（jsDelivr CDN 镜像） | `scripts/build_data.py` |
| Chapter 99 附加税 | `mcphub/data/us_additional_duties.json` | 约 210KB，按原产国列出 301/232 等附加税与生效状态 | 同上 `data/additional_duties.csv` | `scripts/build_data.py` |
| OFAC SDN | 合并进 `sanctions_seed.jsonl.gz` | 约 7,250 条（名称/别名/项目/国别） | `https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV` | `sanctions_refresh()` 或 build 脚本 |
| UN 安理会名单 | 同上 | 合并 | `https://scsanctions.un.org/resources/xml/en/consolidated.xml` | 同上 |
| 贸易统计 | 在线 | — | `https://comtradeapi.un.org/public/v1/preview/C/A/HS` | 实时（带缓存） |

实测状态：随包数据可离线使用；OFAC 与 UN 刷新较慢（约 90s 与更久，合计 1–3 分钟）；`hts.usitc.gov` 对本机 403，故未直接抓取官方站，改用镜像 CSV。税率与附加税政策变动频繁，正式用途请定期重建并核对官方（USITC / CBP / USTR）。

## 4. `us-govcon` — 美国政府合同

| 子源 | 端点 | 鉴权 | 说明 |
|---|---|---|---|
| USAspending | `https://api.usaspending.gov/api/v2` | 无 | 合同/拨款/贷款搜索、计数、Top 承包商、机构支出；端点含 `/search/spending_by_award/`、`/search/spending_by_category/recipient/`、`/agency/toptier_agencies/` 等 |
| FPDS ATOM | `https://www.fpds.gov/ezsearch/FEEDS/ATOM` | 无 | 联邦合同采购数据 feed |
| SAM.gov | `https://api.sam.gov/opportunities/v2/search` | `SAM_API_KEY`（免费申请） | 采购机会；无 Key 时工具返回 `ok:false` 与申请提示，不抛异常 |

实测状态：FPDS 可用；USAspending 在部分网络下出现 TLS 握手失败（环境抖动），代码优雅报错；SAM.gov 需 Key（未配置时路径已验证）。

参考文档：`https://open.gsa.gov/api/`（SAM.gov 与 FPDS 文档）。

## 5. `global-clinical` — 全球临床与药品审批

| 子源 | 端点 | 鉴权 | 说明 |
|---|---|---|---|
| ClinicalTrials.gov v2 | `https://clinicaltrials.gov/api/v2/studies` | 无 | 试验检索/详情/赛道聚合（`trial_landscape` 最多取 300 条） |
| openFDA | `https://api.fda.gov` | 无（可选 Key 提额） | `drug/drugsfda` 审批、`drug/enforcement` 与 `device/enforcement` 召回 |
| PubMed E-utilities | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils` | 无（建议带 tool/email） | esearch + esummary |

全部免 Key；无 Key 时受公共速率限制（约 3 req/s），已内置限速与缓存。

## 6. `global-patent` — 全球专利 FTO

| Provider | 端点 | 鉴权 | 说明 |
|---|---|---|---|
| USPTO Open Data Portal | `https://api.uspto.gov/api/v1/patent/applications/search` | `USPTO_API_KEY`（免费申请） | 首选 |
| EPO OPS | `https://ops.epo.org/3.2/auth/accesstoken`、`.../rest-services/published-data/search`、`.../published-data/publication/docdb/{id}/family` | `EPO_OPS_KEY` + `EPO_OPS_SECRET`（免费 4GB/月） | 支持同族查询（`family_lookup` 仅此 provider） |
| PatentsView | `https://search.patentsview.org/api/v1/patent/` | `PATENTSVIEW_API_KEY`（免费申请） | 备用 |
| 本地 FTS | `mcphub/data/patent_seed.json` | 无 | 仅 6 条示例数据，标注 `sample=true`，仅用于验证链路 |

不可达/未接入：Google Patents、Espacenet、WIPO Patentscope 在本机网络均不可达（DNS/403/超时），因此不做抓取；`USPTO_API_KEY` 未配置时 ODP 不可用。

## 7. 通用基础设施

- 缓存：`~/.mcphub/cache.sqlite`（SQLite + zlib，WAL）；TTL 默认 300s，可按调用覆盖。
- 限速：按 host 串行最小间隔（`MCPHUB_MIN_INTERVAL`，默认 0.8s）。
- 重试：对 429/5xx/网络错误做指数退避。
- UA：默认带 `McpHub/0.1` 标识，可用 `MCPHUB_USER_AGENT` 覆盖。
