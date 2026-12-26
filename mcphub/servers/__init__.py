"""6 个 MCP Server 的注册表。"""

SERVERS = {
    "cn-bidding": {"module": "mcphub.servers.cn_bidding", "port": 8011, "title": "中国招投标商机雷达"},
    "cn-tariff": {"module": "mcphub.servers.cn_tariff", "port": 8012, "title": "中国 HS 归类 / 关税 / 进出口"},
    "trade-compliance": {"module": "mcphub.servers.trade_compliance", "port": 8013, "title": "全球贸易合规（HTS / 制裁 / 贸易）"},
    "us-govcon": {"module": "mcphub.servers.us_govcon", "port": 8014, "title": "美国政府合同（USAspending / FPDS / SAM）"},
    "global-clinical": {"module": "mcphub.servers.global_clinical", "port": 8015, "title": "全球临床与药品审批"},
    "global-patent": {"module": "mcphub.servers.global_patent", "port": 8016, "title": "全球专利 FTO"},
}
