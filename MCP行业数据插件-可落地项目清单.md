# MCP 行业数据外挂：现在能做的国内外具体项目

> 整理时间：2026-12
> 数据来源：GitHub 检索、`awesome-mcp-servers`（99.6k★，收录约 2848 个 server）、MCP 目录站（mcp.so / Smithery / Glama）、npm 官方包。
> `★` 为 GitHub 星标，只代表热度，不代表质量。

## 一、挑选标准

- 数据今天就能拿到（公开源或免费 API）
- 有明确付费方
- 现有 MCP 竞争弱
- 7 天能出 MVP

---

## 二、国内项目（6 个）

### 1. 招投标商机雷达 MCP

- **数据**：全国公共资源交易平台、中国招标投标公共服务平台、中国政府采购网、各省交易中心（公开公告）
- **工具**：`search_bids`（关键词/地区/业主/金额）、`bid_stats`（中标统计）、`competitor_profile`（对手中标画像）、`upcoming_projects`（拟建项目）、`subscribe_alert`（订阅推送）
- **付费方**：企业销售/BD、投标代理、咨询公司、产业园区招商
- **现状**：仅 `handaas/bidding-mcp-server`（12★）、`剑鱼标讯`（0★）——一家独大但很浅
- **7 天 MVP**：3 个省 + 5 个工具 + 远程 MCP + 飞书推送
- **收费**：¥299/月个人、¥2999/月团队、企业 API ¥3–10 万/年

### 2. 中国 HS 归类 + 关税 + 进出口 MCP（可做成全球版）

- **数据**：2026 税则（8972 条）、海关总署统计数据在线查询（月度）、出口退税率文库、监管条件/检验检疫
- **工具**：`classify_hs`（归类建议）、`duty_calc`（关税+增值税+退税率）、`trade_stats`（进出口/贸易伙伴结构）、`regulatory_check`（监管条件）
- **付费方**：外贸工厂、货代、报关行、跨境电商
- **现状**：`hs-code-mcp-server`（4★）、`topease-customs`（5★）；海外 `tariff-resolver`（3★）
- **7 天 MVP**：税则表入库 + 归类检索 + 税费计算器 + 3 个工具
- **收费**：按次 ¥0.5–2/次，企业 ¥1–5 万/年

### 3. 政策补贴与申报日历 MCP

- **数据**：国务院政策文件库、中国政府网、工信部/发改委/科技部/商务部/人社部、地方政策（公开）
- **工具**：`search_policy`（按行业/地区/文号）、`policy_detail`（正文+解读）、`subsidy_match`（企业画像匹配可申报项目）、`deadline_reminder`（申报截止）
- **付费方**：中小企业、产业园/孵化器、代申报服务机构、合规岗
- **现状**：`China-Central-Policy-MCP`（30★）只做国务院检索，没人做"匹配+日历"
- **7 天 MVP**：中央+5 个省政策库 + 补贴匹配规则 + 3 个工具
- **收费**：个人 ¥99/月，机构 ¥1999/月，企业白标

### 4. 电力价格与碳价 MCP

- **数据**：各省电力交易中心公开信息（现货/中长期）、发改委代理购电价格公告、中电联、秦皇岛煤价、全国碳市场（上海环交所）
- **工具**：`spot_price`（各省现货分时价）、`agency_price`（代理购电）、`coal_price`、`carbon_price`、`price_forecast`（简单时序预测）
- **付费方**：售电公司、高耗能工厂、储能/虚拟电厂、投研
- **现状**：现有电力 MCP 全是仿真/运维（`power-ops-mcp` 0★、`VoltPilot` 11★），没有价格数据
- **7 天 MVP**：5 个省的日前价格 + 代理购电 + 3 个工具
- **收费**：¥999–9999/月，企业数据 API ¥5 万+/年

### 5. 医药集采/医保/审批 MCP

- **数据**：NMPA 药品批文、国家医保局（医保目录/集采中选/谈判）、CDE 审评进度、各省药采平台
- **工具**：`drug_approval`（批文/企业/剂型）、`reimbursement_code`（医保编码/报销类别）、`procurement_result`（集采中选/降幅）、`cde_progress`（审评状态）
- **付费方**：药企市场/准入、医药流通、医药基金
- **现状**：`termonline-mcp`（7★）、`drugcode`（0★）——几乎空白
- **7 天 MVP**：医保目录 + 集采批次库 + 3 个工具
- **收费**：¥1999–9999/月，药企年费 ¥10 万+

### 6. 农产品与生猪价格 MCP

- **数据**：农业农村部（批发价 200 指数/周报/能繁存栏）、发改委猪粮比价、商务部、国家统计局
- **工具**：`hog_price`（生猪/仔猪/白条）、`wholesale_index`（批发价 200 指数）、`breeding_stock`（存栏/出栏）、`feed_cost`（玉米/豆粕）
- **付费方**：养殖企业、饲料厂、期货交易者、农业投研
- **现状**：`handaas/agriculture-mcp-server`（2★）——单点
- **7 天 MVP**：官方周报结构化 + 4 个工具
- **收费**：¥199–999/月，产业客户 ¥3 万/年

---

## 三、海外项目（6 个）

### 7. 全球贸易合规 MCP（Trade Compliance）

- **数据**：USITC HTS API、美国 CROSS 裁定、EU TARIC、WCO HS、OFAC SDN、BIS Entity List、EU/UN 制裁名单、UN Comtrade
- **工具**：`hts_lookup`、`duty_calc`（MFN/301/232/反倾销）、`sanctions_screen`（实体/个人筛查）、`trade_stats`、`origin_rules`
- **付费方**：跨境电商、货代、报关行、出海制造、合规/SaaS 厂商
- **现状**：`tariff-resolver`（3★）、`freightutils-mcp`（9★）、`verilexdata-mcp`（按次）——都很新
- **7 天 MVP**：HTS + 301 条款 + OFAC 名单 + 3 个工具
- **收费**：按次 $0.01–0.05（x402/Stripe）、订阅 $49–499/月

### 8. 美国政府合同 MCP（GovCon）

- **数据**：SAM.gov Opportunities API（免费 key）、USAspending API、FPDS ATOM feed、USASpending 合同历史
- **工具**：`search_opportunities`（NAICS/关键词/截止日）、`contract_awards`（中标历史）、`incumbent_analysis`（现任承包商画像）、`teaming_partners`、`deadline_alerts`
- **付费方**：美国联邦承包商、GovCon 咨询、BD 团队
- **现状**：`cliwant/mcp-sam-gov`（21★，150 工具）已验证，但还很粗糙
- **7 天 MVP**：Opportunities + Awards + 3 个工具
- **收费**：$99–999/月，企业 $10k+/年

### 9. 全球临床与药品审批 MCP

- **数据**：ClinicalTrials.gov API v2、openFDA（Drugs/Devices/Recalls）、EMA、WHO ICTRP、PubMed E-utilities、中国 CDE
- **工具**：`trial_search`（靶点/适应症/分期/地区）、`trial_landscape`（竞争格局统计）、`drug_approval`（FDA/EMA/NMPA）、`safety_signal`（不良事件/召回）、`site_feasibility`（研究中心）
- **付费方**：Biotech/药企 BD、CRO、临床运营、医药投资
- **现状**：`biomcp`（708★）、`clinicaltrialsgov-mcp`（104★）——通用检索强，"竞争格局/BD 决策"弱
- **7 天 MVP**：ClinicalTrials 检索 + 竞争格局统计 + 2 个工具
- **收费**：$99–999/月，药企年费 $20k+

### 10. 全球电网碳强度与电价 MCP

- **数据**：ENTSO-E Transparency API（欧洲，免费 token）、EIA API（美国，免费 key）、National Grid ESO（英国）、AEMO（澳洲）、Electricity Maps 免费层
- **工具**：`grid_carbon_intensity`（实时/预测）、`power_price`（日前/实时）、`generation_mix`（发电结构）、`clean_window`（未来 72h 最绿时段）
- **付费方**：数据中心/云、ESG 报告、储能/交易、出海制造
- **现状**：`GridSight`（15★，NREL）、`mcp-electricity-maps`（0★）——刚起步
- **7 天 MVP**：EIA + ENTSO-E + 3 个工具
- **收费**：$49–299/月，企业 $10k+/年

### 11. 全球专利 FTO MCP

- **数据**：PatentsView API（美国）、EPO OPS（免费 4GB/月）、WIPO PATENTSCOPE、Google Patents BigQuery 公共数据集、CNIPA
- **工具**：`patent_search`（关键词/申请人/CPC/同族）、`family_lookup`（同族与法律状态）、`fto_screen`（权利要求比对）、`assignee_landscape`（申请人/技术布局）
- **付费方**：IP 代理所、研发企业、出海硬件公司、投资
- **现状**：海外只有按次 x402 零散服务，国内 `handaas/patent-mcp-server`（32★）、智慧芽 Skill——空白明显
- **7 天 MVP**：PatentsView + EPO OPS + 3 个工具
- **收费**：$99–499/月，企业 $15k+/年

### 12. 全球公司情报与 KYB MCP

- **数据**：GLEIF LEI API（免费）、Companies House API（英国免费 key）、SEC EDGAR（美国免费）、OpenSanctions（非商用免费，商用付费）、各国企业登记
- **工具**：`entity_resolve`（名称→唯一实体）、`company_profile`（注册/股东/高管）、`sanctions_check`、`ownership_chain`（股权穿透）、`adverse_media`
- **付费方**：跨境贸易、金融机构 KYB、律所、采购
- **现状**：`Equibles`（260★）偏 SEC；国内 `DevnorsAI`（995★）靠打包——"全球"KYB 仍空
- **7 天 MVP**：GLEIF + Companies House + OFAC + 3 个工具
- **收费**：按次 $0.05–0.2，订阅 $199–999/月

---

## 四、横向项目（都适用）

- **行业事件雷达**：给上面任意一个行业加"订阅→事件抽取→去重→飞书/企微/邮件/Webhook 推送"，参考 TrendRadar（64,797★）的通用版打法，做垂直版。
- **MCP 代运营/白标**：帮有数据的行业厂商（卓创、隆众、Mysteel、米内、智慧芽）做 MCP 封装 + 计费 + 上架魔搭/百炼/火山/腾讯云，按年费或分成收费。

---

## 五、怎么选

- 国内首选：**招投标商机**（公开数据最多、付费方最清晰、竞争最弱）→ 第二 **HS/关税**（可顺带做海外版）。
- 海外首选：**全球贸易合规**（HTS+制裁筛查，按次收费天然适配 x402/Stripe）→ 第二 **美国政府合同**（`mcp-sam-gov` 已验证需求）。
- 如果只有一个人 + 一周：先做 **招投标商机 MCP** 或 **贸易合规 MCP**，3–5 个工具足够验证付费意愿；别做 50 个工具。

---

## 六、7 天 MVP 节奏

| 天 | 事情 |
| --- | --- |
| D1–D2 | 采集 + 清洗 |
| D3 | 入库（DuckDB/PG） |
| D4 | 查询层 + 缓存 |
| D5 | MCP 工具 3–5 个 + 远程 Streamable HTTP |
| D6 | API Key + 限流 + 计费 |
| D7 | 上线（npm `npx` + 魔搭/百炼/火山 + Claude/Cursor 配置）+ README |

---

## 七、合规提醒

- OpenSanctions 商用需授权；行情、医保、集采数据来自官方公开渠道时也要看站点条款与 robots
- 招标公告可公开检索但别整站搬运
- 涉及自然人（股东、法人）注意 PIPL
- 金融数据不得荐股（投顾资质）；医疗/法律内容加免责

---

# 附录 A：国外 MCP 项目全清单（按行业）

## 金融投研
- **FinanceToolkit**（5682★）— 1400+ 财务指标、30+ 数据源，内置 MCP server
- **digital-oracle**（1119★）— 34 路免密实时宏观/现实价格源（Polymarket、FRED、CFTC、GPU 价格、上海金溢价、航运）
- **maverick-mcp**（746★）— Yahoo Finance：期权、财报、SEC 文件、选股、回测
- **alpaca-mcp-server**（1230★）— Alpaca 官方，股票/ETF/加密/期权交易
- **Massive（原 Polygon.io）MCP**（405★）— 官方行情数据
- **alpha_vantage_mcp**（233★）— Alpha Vantage 官方
- **sec-edgar-mcp**（398★）— SEC EDGAR 文件
- **fred-mcp-server**（136★）— 美联储经济数据
- **Equibles**（260★）— XBRL 财报、13F 持仓、内幕与国会交易
- **longbridge-mcp**（19★）— 美股/港股券商
- **SiftingIO MCP** — 股票/外汇/加密/大宗/基本面
- **the-stall** — x402 按次：期权链、宏观、国会交易
- **OilpriceAPI MCP** — 油气现货/期货曲线/价格提醒
- **2s-io/sdk** — x402 按次：行情/判例/专利/联邦公报/论文

## 法律政务
- **CourtListener MCP**（15★，FreeLawProject 官方）— 判例、docket
- **mcp-sam-gov**（21★）— 美国联邦+州采购/支出/法规，150 个工具
- **tw-legal-rag**（404★，中国台湾）— 2294 万笔裁判书、现行法条、行政函释
- **Pasal**（295★，印尼）— 法律平台 MCP + REST
- **awesome-mcp-korea**（275★）— 韩国法律/商务/公共数据索引
- **mcp-swiss / mcp-turkiye / ibge-br-mcp / mcp-bangladesh** — 国家级公共数据 MCP
- **gov-data-mcp** — EPA/FEMA/USGS/NOAA/FAA/FDIC 等美国政府开放数据

## 医疗生科
- **biomcp**（708★）— PubMed、ClinicalTrials、ClinVar、openFDA
- **healthcare-mcp-public**（135★）— FDA/PubMed/MedDRA/ICD-10/DICOM
- **clinicaltrialsgov-mcp-server**（104★）— 试验检索、受试者匹配
- **fhir-mcp-server**（145★，WSO2）— 任意 FHIR 服务器转 MCP
- **mcp-simple-pubmed**（174★）— PubMed 检索
- **Taiwan-Health-MCP**（183★）— 台湾健保、ICD-10、SNOMED、TFDA 药品
- **mcp-eudamed** — 欧盟医疗器械数据库
- **HealthChain** — 带类型校验的 FHIR 工具

## 供应链物流航运海关
- **SupplyMaven** — 中断指数、港口拥堵、边境延误、运费
- **vessel-traffic-mcp**（9★）— AIS、船舶轨迹、船期
- **marinetraffic-mcp-server**（9★）— 船位、靠港、航程 ETA
- **Cargofy ATLAS**（20★）— 通用物流 MCP：TMS/WMS 对接
- **Warp Agent MCP**（8★）— 美国 LTL/FTL 报价、下单、跟踪
- **parcel-shipping-rates-mcp** — USPS/UPS/FedEx/DHL 实时运费比价
- **tariff-resolver**（3★）— 美国 HTS、301 条款、落地成本
- **freightutils-mcp**（9★）— 危化/海关/运费参考数据
- **openswissdata**（2★）— 瑞士关税 TARES、FINMA 登记

## 能源电力碳
- **PowerMCP**（265★）— PowerWorld/PSSE/OpenDSS 电力系统仿真
- **EnergyPlus-MCP**（136★，LBNL 官方）— 建筑能耗仿真
- **GridSight**（15★，NREL 官方）— 电网地图、机组、线路、逐时结果
- **energy-grid-mcp-server** — 电价、CO2 强度、发电结构、绿电时段
- **mcp-electricity-maps** — Electricity Maps 实时碳强度
- **greencalculus-mcp** — 排放因子、碳核算
- **dchub-mcp-server** — 数据中心/电力/天然气情报

## 大宗原材料
- **OilpriceAPI** — 油气
- **SiftingIO** — 大宗/外汇/股票/加密
- **digital-oracle** — 含 GPU/LLM 价格、航运、黄金溢价
- 化工/钢铁/有色：无成熟开源 MCP（空白）

## 农业食品
- **agrobr-mcp**（巴西）— CEPEA/CONAB/IBGE 价格、产量、气候
- **ibge-br-mcp**（巴西）— 人口、地理、经济统计
- **USDA 系**（多为营养/食品库，非农情数据）

## 天气环境
- **weather-mcp-server**（247★）
- **open-meteo-mcp**（76★）
- **weather-intel-mcp** — NWS 预报预警 + USGS 地震
- **ambee-mcp** — 空气质量、花粉、天气
- **wildfire-mcp-server** — NASA FIRMS 野火

## 房地产
- **real-estate-mcp**（78★）— 搜索、估值、房贷、投资分析
- **zillow-mcp-server**（55★）
- **batchdata-mcp-real-estate**（33★）— 房产/地址 API
- **Repliers MCP**（22★）— 挂牌检索、市场统计
- **HomeHarvest**（780★，库）— 美国在售/成交/租赁数据

## 电商零售
- **amzn/selling-partner-agentic-toolkit**（68★，亚马逊官方）— SP-API 卖家后台
- **agent-central-mcp** — 亚马逊卖家/广告数据
- **HasData amazon-mcp / walmart-mcp** — 商品、评论、卖家、buy-box
- **amazon-scraper-v2**（253★）— 20 国实时商品/评论/BSR
- **shopscout-mcp** — Shopify 比价
- **reefapi-mcp** — 电商/社交/房产/招聘网页数据

## 招聘人力
- **openhire** — Greenhouse/Lever/Ashby/北森 ATS 职位
- **mcp-gtm-suite** — 招聘信号、技术栈、ICP 线索
- **echoloc-mcp** — 从招聘数据推技术栈
- **bouncewatch/mcp** — 融资、高管、合作事件

## 新闻情报
- **freshcontext-mcp** — GitHub/HN/arXiv/YC/金融/招聘，带时间戳
- **mcp-techTrend** — arXiv/PubMed/GitHub/HF/openFDA 趋势
- **bouncewatch/mcp** — 公司事件追踪

## 专利知识产权
- **2s-io/sdk** — 专利/判例/联邦公报按次
- **verilexdata-mcp** — 专利/SEC/OFAC/NPI 按次
- 官方 Google Patents/EPO MCP 仍少（空白）

## 旅游出行
- **mcp-amadeus**（61★）— Amadeus 航班/酒店
- **APIbase** — Amadeus/Sabre 按次
- **DragonMCP** — 美团/滴滴/支付宝/高德/12306/淘宝京东

## 工业制造
- **forge-mcp** — 跨 OEM 设备遥测
- **bagel** — ROS bag/MCAP/CAN/MQTT 机器人数据
- **predictive-maintenance-mcp** — 振动、轴承故障（ISO 20816-3）
- **PowerMCP / EnergyPlus-MCP** — 电力与能耗仿真

---

# 附录 B：国内 MCP 项目全清单（按行业）

## 金融投研
- **同花顺官方 Financial-API**（7962★）— A 股行情/财报/指数/板块，API+MCP+CLI+Python
- **go-stock**（8480★）— 本地智能分析工作台，REST+MCP
- **stock-api**（2075★）— A 股/美股/港股/场内基金，Node/CLI/MCP
- **CNEquity**（1247★）— A 股本地数据湖，86 个日更数据集，MCP 原生
- **TickDB**（990★）— 全球实时行情 API/Skill/CLI/MCP/REST/WS
- **FinanceMCP**（886★）— Tushare + Binance，股/基/债/宏观/加密
- **Wind AliceMarket**（284★，Wind 官方）— 股/债/基/期/期权/宏观/行业/研报/会议
- **akshare-one-mcp**（249★）、**mcp-eastmoney**（东财资金流/板块）、**mcp-baostock-server**、**ashare-mcp**（财报勾稽）、**cn-funds-mcp**
- **a-share-mcp**（152★）— 连板天梯、龙虎榜、游资、期货金价
- **longbridge-mcp**（19★）— 美股/港股
- **cnaps**（59★）— 银行公开信息
- **awesome-finai-tools-zn**（54★）— 中国金融 AI 工具全景图

## 法律政策公共数据
- **DevnorsAI/devnors-data-mcp**（995★）— 一个 Key：裁判文书/法规/工商/HS 编码/专利/招投标/高考
- **China-Central-Policy-MCP**（30★）— 国务院政策检索与正文抓取
- **mcp-cnbs**（9★）— 国家统计局
- **tw-legal-rag**（404★）— 台湾裁判书/法条
- **Taiwan-Health-MCP**（183★）— 台湾健保/药品
- **TDX MCP** — 台湾交通部开放数据

## 企业工商风控
- **handaas/mcp-server**（13★）— 旷湖企业大数据：工商/风险/知产/地理/经营
- **handaas/enterprise-mcp-server**（5★）— 股东/对外投资/分支机构/主要人员
- **qcc-mcp-batch**（6★）— 企查查 67 字段批量抓取（非官方）
- **THMCP**（7★）— 工商/快递/运营商三要素/发票查验
- **financial-services-qcc** — 银行 KYB、PE/VC 尽调

## 招投标
- **handaas/bidding-mcp-server**（12★）— 中标统计、招标统计、采购统计、拟建项目
- **dsh-jianyu-biaoxun-mcp** — 剑鱼标讯
- **zhaobiao**（0★，招标网）、**deepseek-tender-crosscheck-mcp**（双向复核）
- **business-opportunity-skill** — 招投标+招聘+融资商机识别

## 海关外贸
- **topease-customs-mcp-server**（5★）— 238 国海关贸易数据
- **hs-code-mcp-server**（4★）— 2026 税则 8972 条，归类+税费计算
- DevnorsAI 内含 HS 编码查询

## 航运物流
- **clarksons-sin-codex**（0★）— 克拉克森航运研究只读 MCP
- **kuaidi100-MCP**（14★，快递 100 官方）— 快递查询、运费、时效预估
- **DragonMCP** — 美团/饿了么/滴滴/12306/淘宝京东

## 电力能源碳
- **power-ops-mcp** — 电力运维问数
- **tianji-power-mcp** — 电力气象、风光理论出力
- **Electricity-hot-topics** — 165 个电力信源日报 + API/MCP
- **VoltPilot**（11★）— OpenDSS 潮流、承载力仿真
- **jimu-lca-mcp** — 产品碳足迹 LCA
- **carbonpulse-qianyu** — 交通碳排诊断
- **麦麦碳账本**（1292★）— 基于麦当劳 MCP 的 ToC 碳足迹 Skill

## 化工钢铁大宗
- 无成熟开源 MCP（仅 TickDB 覆盖大宗行情）— 最大空白

## 医药医保
- **termonline-mcp**（7★）— 医学术语、医保编码、MeSH、诊疗手册
- **drugcode**（0★）— 医保药品分类与代码
- 药智/米内/丁香园 Insight 暂无公开 MCP

## 汽车新能源
- **handaas/vehicle-mcp-server**（3★）— 品牌/门店/车型/销量
- **vehix-agent**（5★）— 新能源车队运维（GB/T 32960）
- **ev-diagnosis-mcp**（2★）— 故障码、诊断、通病

## 农业
- **handaas/agriculture-mcp-server**（2★）— 农产品价格、批发市场、价格指数、市场报告

## 专利知识产权
- **handaas/patent-mcp-server**（32★）— 专利搜索、统计
- **china-patent-figure-skill**（103★）— 专利附图自动生成（Skill/MCP/CLI）
- **patsnap-patent-skill-suite**（6★）— 智慧芽 MCP 接入，FTO/撰写/审查答复

## 房地产
- **China-Real-Estate_mcp**（0★）— 住宅投资分析
- **real-estate-ai-agent** — Bright Data 抓取房源

## 舆情热点
- **TrendRadar**（64,797★）— 35+ 平台热点聚合 + MCP + 推送（飞书/企微/钉钉）
- **bobkingdom/TrendRadar**（110★）、**TrendReader**（57★）
- **fanqie-radar**（44★）— 番茄小说榜单 + MCP

## 招聘
- **boss-zhipin-mcp**（185★）— BOSS 直聘招聘者侧
- **mcp-jobs**（161★）— BOSS/猎聘/51job/智联四平台搜索
- **job_radar**（132★）— 校招/实习/社招 + 招聘日历
- **Boss-Claw**（116★）— 求职自动投递

## 电商零售
- **pdd-mcp-server**（17★）— 拼多多商家 39 工具
- **vibe-seller**（270★）— 跨境卖家自动化（亚马逊/美客多/千牛）
- **店店通 MCP** — 餐饮/零售/汽车后市场门店数据
- **快递 100 MCP**（14★）

## 气象
- **qc-meteo**（298★）— 3577 城天气 + 中央气象台预警 + ECMWF/GFS/GRAPES + ERA5
- **TQ-MCP**（5★）— 天擎 CMADAAS 取数/绘图
- **tjweather**（6★）— 天机气象 API

## 地图本地生活
- **@amap/amap-maps-mcp-server**（高德官方）、**@baidumap/mcp-server-baidu-map**（百度地图官方）、**@larksuiteoapi/lark-mcp**（飞书官方）
- **china-travel-kit**（154★）— 入境游数据 CLI/API/MCP
- **DragonMCP** — 美团/滴滴/12306/淘宝京东

## 半导体
- 无数据类 MCP（空白）

---

# 附录 C：空白对照与市场数据

## 对照结论：两边都缺、现在能做的项目

- **招投标/政府采购**：美国 `mcp-sam-gov`（21★，150 工具）已跑通；国内只有 handaas（12★）一家 —— 做"中国版 sam.gov"：标讯+中标+拟建+对手画像。
- **化工/大宗现货**：国外只有油气与行情（OilpriceAPI、SiftingIO），国内 0 —— 生意社/卓创/隆众授权，价格+开工率+库存+检修。
- **航运运价**：国外只做 AIS（vessel-traffic、marinetraffic），国内仅 1 个只读 skill —— SCFI/CCFI+港口拥堵+船期。
- **电力现货**：国外 GridSight/Electricity Maps 偏欧美，国内只有运维/仿真 —— 各省现货价+代理购电+煤价+碳价。
- **关税/HS/落地成本**：国外 tariff-resolver/freightutils 刚起步，国内 hs-code 刚出现 —— 全球关税+归类+落地成本。
- **医药/集采/医保**：国外 biomcp/ClinicalTrials 很强，国内 termonline（7★）/drugcode（0★）—— NMPA+医保目录+集采中选。
- **半导体**：国内外都无数据型 MCP —— WSTS/SEMI/TrendForce+出口管制。
- **房地产**：国外 Zillow/BatchData/HomeHarvest 成熟，国内 0★ —— 70 城+中指/克而瑞+土地成交。
- **汽车新能源**：国内 handaas（3★）单点 —— 乘联会周度销量+上险量+锂价。
- **农业生猪**：巴西 agrobr 已验证"国家级农情 MCP"，国内 handaas（2★）—— 农业农村部+涌益猪价+USDA。
- **专利 IP**：国内 handaas（32★）+智慧芽，国外只有零散 x402 —— FTO/同族/法律状态。
- **企业工商风控**：国内 DevnorsAI（995★）+企查查系，国外 Equibles/SupplyMaven —— KYB+股权穿透+司法风险。

## 被验证的 6 种打法

- 一个 Key 打包中国数据：DevnorsAI（995★）
- 垂直 MCP 工厂：handaas 一城一行业 server（招投标/专利/企业/汽车/农业）
- 数据源官方自建：同花顺、Wind、TickDB、Alpha Vantage、Alpaca、Amazon SP-API、高德、百度、飞书、快递 100
- 事件雷达 + 推送：TrendRadar（64,797★）
- 按次付费 x402：the-stall、2s-io、verilexdata、Agent402
- 国家级公共数据 MCP：mcp-swiss、mcp-turkiye、awesome-mcp-korea、ibge-br、mcp-cnbs

## 市场数据

- `awesome-mcp-servers`：99.6k★，约 2848 个 server
- 行业中金融类最多（535 个），其中带中国元素的约 19 个
- 空白度排序（GitHub 关键词仓库量级）：化工 0 → 航运 1 → 钢铁 1 → 房地产 2 → 半导体 4 → 医保 4 → 医药 6 → 电力 7 → 海关 10 → 招投标 17 → 招聘 42 → A股 201
