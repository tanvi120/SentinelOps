/**
 * Backend timestamps may come without a UTC offset (naive datetimes written as UTC by the database layer).
 * Treat offset-less values as UTC so they render correctly in the browser's local time.
 */
export function parseDate(value: string): Date {
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
  return new Date(hasZone ? value : value + "Z");
}

export function fmtDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = parseDate(value);
  if (isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function fmtTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = parseDate(value);
  return isNaN(d.getTime()) ? value : d.toLocaleTimeString();
}

export function fmtMs(ms: number | null | undefined): string {
  return ms === null || ms === undefined ? "—" : `${Math.round(ms)} ms`;
}

export function fmtPct(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${v.toFixed(1)}%`;
}

export function relTime(value: string | null | undefined): string {
  if (!value) return "never";
  const diff = Date.now() - parseDate(value).getTime();
  if (isNaN(diff)) return value;
  const s = Math.max(0, Math.round(diff / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}

export function titleCase(s: string): string {
  return s.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Pretty-print JSON-ish strings (evidence is stored as text); falls back to the raw string. */
export function prettyJson(raw: string | null | undefined): string {
  if (!raw) return "";
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
}
