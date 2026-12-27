export const NA = "Not available";
type N = number | null | undefined;
const missing = (v: N): v is null | undefined => v === null || v === undefined || Number.isNaN(v);

export const money = (v: N) => (missing(v) ? NA : v.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }));
export const moneyShort = (v: N) => (missing(v) ? NA : Math.abs(v) < 10_000 ? money(v) : v.toLocaleString("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1 }));
export const percent = (v: N, digits = 0) => (missing(v) ? NA : `${v.toFixed(digits)}%`);
export const share = (v: N, digits = 0) => (missing(v) ? NA : percent(v * 100, digits));
export const number = (v: N, digits = 0) => (missing(v) ? NA : v.toLocaleString("en-US", { maximumFractionDigits: digits }));
export const compact = (v: N) => (missing(v) ? NA : v.toLocaleString("en-US", { notation: v >= 10_000 ? "compact" : "standard", maximumFractionDigits: 1 }));
export const hours = (v: N) => (missing(v) ? NA : `${number(v)} h`);

/** Dates arrive as YYYY-MM-DD and are shown as calendar days, never shifted by time zone. */
const parse = (d: string) => new Date(`${d.slice(0, 10)}T00:00:00Z`);
const fmt = (o: Intl.DateTimeFormatOptions) => (d: string | null | undefined) => (d ? parse(d).toLocaleDateString("en-GB", { ...o, timeZone: "UTC" }) : "Not set");
export const day = fmt({ day: "numeric", month: "short", year: "numeric" });
export const dayShort = fmt({ day: "numeric", month: "short" });
export const month = fmt({ month: "short", year: "2-digit" });
export const monthLong = fmt({ month: "long", year: "numeric" });
export const daysBetween = (a: string, b: string) => Math.round((parse(b).getTime() - parse(a).getTime()) / 86_400_000);
export const addDays = (d: string, n: number) => new Date(parse(d).getTime() + n * 86_400_000).toISOString().slice(0, 10);
/** A calendar date with its weekday, for greetings. */
export const longDay = (d: string) => parse(d).toLocaleDateString("en-US", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
/** Department names for chart axes. */
export const shortDepartment = (name: string) => ({ "Administration & Business Operations": "Admin", "Marketing & MOREtv": "Marketing", "Website & Digital Management": "Digital", "Green Energy": "Energy", "Community Development": "Community", "Youth Entrepreneurship": "Youth" })[name] ?? name;
export const plural = (n: number, word: string, many = `${word}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? word : many}`;
