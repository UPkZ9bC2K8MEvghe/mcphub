import type { ToolResult } from "./types";

export function nowIso(): string {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

export function ok(
  data: unknown,
  source: string,
  warnings?: string[],
): ToolResult {
  const out: ToolResult = { ok: true, data, source, as_of: nowIso() };
  if (warnings?.length) out.warnings = warnings;
  return out;
}

export function fail(
  error: string,
  opts: { source?: string; hint?: string } = {},
): ToolResult {
  return { ok: false, error, as_of: nowIso(), ...opts };
}

export async function fetchJson(
  url: string,
  init?: RequestInit,
  timeoutMs = 25000,
): Promise<any> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const response = await fetch(url, {
      ...init,
      signal: ctrl.signal,
      headers: {
        "user-agent": "mcphub-cloudflare/1.0 (+https://github.com/UPkZ9bC2K8MEvghe/mcphub)",
        ...(init?.headers ?? {}),
      },
    });
    const text = await response.text();
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${text.slice(0, 180)}`);
    }
    try {
      return JSON.parse(text);
    } catch {
      throw new Error(`上游返回非 JSON：${text.slice(0, 120)}`);
    }
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchText(
  url: string,
  init?: RequestInit,
  timeoutMs = 25000,
): Promise<{ text: string; status: number }> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const response = await fetch(url, {
      ...init,
      signal: ctrl.signal,
      headers: {
        "user-agent": "mcphub-cloudflare/1.0 (+https://github.com/UPkZ9bC2K8MEvghe/mcphub)",
        ...(init?.headers ?? {}),
      },
    });
    return { text: await response.text(), status: response.status };
  } finally {
    clearTimeout(timer);
  }
}

export function clampInt(value: unknown, fallback: number, min: number, max: number): number {
  const parsed = Number(value ?? fallback);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.max(min, Math.min(Math.trunc(parsed), max));
}

export function digitsOnly(value: unknown): string {
  return String(value ?? "").replace(/\D/g, "");
}

export function cleanHtml(value: unknown): string {
  return String(value ?? "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, " ")
    .trim();
}

export function dateOnly(offsetDays = 0): string {
  const date = new Date(Date.now() + offsetDays * 86400_000);
  return date.toISOString().slice(0, 10);
}

export function topCounts(values: string[], limit = 10) {
  const counts = new Map<string, number>();
  for (const value of values) {
    if (value) counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([key, count]) => ({ key, count }));
}

export function mcpResult(result: ToolResult) {
  return {
    isError: !result.ok,
    content: [{ type: "text" as const, text: JSON.stringify(result) }],
  };
}

