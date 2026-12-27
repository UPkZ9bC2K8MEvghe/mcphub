export interface Env {
  DB: D1Database;
  MCP_API_KEYS?: string;
  SAM_API_KEY?: string;
  USPTO_API_KEY?: string;
  PATENTSVIEW_API_KEY?: string;
}

export type ToolResult = {
  ok: boolean;
  data?: unknown;
  error?: string;
  source?: string;
  as_of?: string;
  hint?: string;
  warnings?: string[];
};

