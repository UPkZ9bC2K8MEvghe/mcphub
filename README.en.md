# mcphub — Industry Data MCP Servers

Six production-ready MCP servers that plug live industry data into LLMs and agents (Cursor, Claude Code, Codex, or any MCP client). No website, no SDK — just standard **Streamable HTTP** MCP endpoints plus a CLI and stdio mode for local use.

> 中文说明见 [README.md](./README.md)。

## Servers

| Server | What it does | Data source | API key |
|---|---|---|---|
| `cn-bidding` | China government procurement & tender opportunities: search, detail, stats, competitor winning-history | ccgp.gov.cn public pages | none |
| `cn-tariff` | China HS classification, duty/VAT/rebate calculation, import-export stats | 365area tariff pages + UN Comtrade | none |
| `trade-compliance` | US HTS lookup, Chapter 99 additional duties (301/232), duty calculator, OFAC + UN sanctions screening, trade stats | Bundled US HTS (29,861 lines), OFAC SDN, UN list, UN Comtrade | none |
| `us-govcon` | US federal contract awards, counts, top recipients, agency spending, FPDS contracts, SAM.gov opportunities | USAspending, FPDS, SAM.gov | SAM.gov key (free) for opportunities |
| `global-clinical` | Clinical trial search/detail/landscape, FDA drug approvals & recalls, PubMed literature | ClinicalTrials.gov v2, openFDA, PubMed | none |
| `global-patent` | Patent search/detail/family/assignee landscape, FTO triage | USPTO ODP, EPO OPS, PatentsView, local index | free key for live patent data |

All tools return a unified envelope: `{ok, data, source, as_of, warnings?}` on success, `{ok: false, error, hint?}` on failure.

## Remote MCP endpoints

Replace `<YOUR_HOST>` with your deployed host (for example `https://mcphub-xxxx.onrender.com`).

| Endpoint | Tools |
|---|---|
| `https://<YOUR_HOST>/cn-bidding/mcp` | `search_bids`, `bid_detail`, `bid_stats`, `competitor_profile` |
| `https://<YOUR_HOST>/cn-tariff/mcp` | `search_hs`, `hs_detail`, `duty_calc`, `trade_stats` |
| `https://<YOUR_HOST>/trade-compliance/mcp` | `hts_lookup`, `additional_duties`, `duty_calc`, `sanctions_screen`, `sanctions_refresh`, `trade_stats` |
| `https://<YOUR_HOST>/us-govcon/mcp` | `search_awards`, `award_count`, `top_recipients`, `agency_spending`, `search_opportunities`, `fpds_search` |
| `https://<YOUR_HOST>/global-clinical/mcp` | `search_trials`, `trial_detail`, `trial_landscape`, `drug_approvals`, `safety_recalls`, `literature_search` |
| `https://<YOUR_HOST>/global-patent/mcp` | `providers_status`, `patent_search`, `patent_detail`, `family_lookup`, `assignee_landscape`, `fto_screen` |

Authentication: send your API key as `x-api-key: <key>` or `Authorization: Bearer <key>`.

Optional: set `MCP_ALLOWED_HOSTS=mcp.example.com` to restrict accepted `Host` headers; by default host validation is disabled so the gateway can sit behind any domain or reverse proxy (auth is enforced by API key).

### Client configuration

Cursor / Claude Desktop style (`mcp.json`):

```json
{
  "mcpServers": {
    "trade-compliance": {
      "url": "https://<YOUR_HOST>/trade-compliance/mcp",
      "headers": { "x-api-key": "<key>" }
    }
  }
}
```

Claude Code:

```bash
claude mcp add --transport http trade-compliance https://<YOUR_HOST>/trade-compliance/mcp --header "x-api-key: <key>"
```

Codex CLI (`~/.codex/config.toml`):

```toml
[mcp_servers.trade-compliance]
url = "https://<YOUR_HOST>/trade-compliance/mcp"
bearer_token_env_var = "MCPHUB_TOKEN"
```

## Local install (stdio or HTTP)

```bash
git clone https://github.com/UPkZ9bC2K8MEvghe/mcphub.git
cd mcphub
pip install -r requirements.txt

# Use a server over stdio (add this under "mcpServers" with command/args)
python -m mcphub.cli serve trade-compliance

# Or run all 6 servers behind one HTTP gateway
python -m mcphub.cli gateway --host 127.0.0.1 --port 8080 --api-key dev-key
```

## Why mcphub

- **Actually runnable offline**: US HTS, Chapter 99 duties, OFAC/UN sanctions lists, China HS seed data and a sample patent index are bundled, so the compliance server works without any API key or network.
- **Polite crawlers**: per-host rate limiting, retries with backoff, and a SQLite HTTP cache for every outbound request.
- **Unified tool envelope**: every tool returns `{ok, data, source, as_of, warnings?}`, so agents can cite the source and timestamp and recover from errors.
- **Deploy-ready**: single-port gateway with multi-key auth, per-key rate limit, `/healthz`, Dockerfile, docker-compose, Render blueprint, Cloudflare Tunnel support.

## Data sources & compliance

All data comes from public sources: ccgp.gov.cn, 365area, UN Comtrade, USAspending, FPDS, SAM.gov, ClinicalTrials.gov, openFDA, PubMed, USPTO/EPO/PatentsView, OFAC, UN Security Council.

Tax, tariff, sanctions, patent FTO and medical outputs are **informational only** and not legal, medical or investment advice. See [docs/DATA_SOURCES.md](./docs/DATA_SOURCES.md) and [docs/COMPLIANCE.md](./docs/COMPLIANCE.md).

## Status

- 40 automated tests (`python -m pytest`), network mocked.
- `global-patent` without a configured key serves a small `sample=true` index for pipeline testing only — configure `USPTO_API_KEY` / `EPO_OPS_KEY` / `PATENTSVIEW_API_KEY` for live data.
- `us-govcon.search_opportunities` requires a free `SAM_API_KEY`.

## License

See the LICENSE file in this repository.
