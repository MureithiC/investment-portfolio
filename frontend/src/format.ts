export const money = (v: number | null | undefined, currency: string, digits = 0) =>
  v == null ? "–" : `${currency} ${v.toLocaleString("en", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const signedMoney = (v: number | null | undefined, currency: string) =>
  v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${money(Math.abs(v), currency)}`;
export const compact = (v: number) =>
  Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(v);
export const pct = (v: number | null | undefined, sign = true) =>
  v == null ? "–" : `${sign && v > 0 ? "+" : ""}${(v * 100).toFixed(1).replace("-", "−")}%`;
export const share = (v: number) => (v > 0 && v < 0.01 ? "<1%" : `${Math.round(v * 100)}%`);
export const quantity = (v: number) => v.toLocaleString("en", { maximumFractionDigits: 8 });
// Dates arrive as plain days; pin them to UTC so they never shift by a timezone.
const day = (o: Intl.DateTimeFormatOptions) => (d: string | null | undefined) =>
  d ? new Date(`${d.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { ...o, timeZone: "UTC" }) : "–";
export const date = day({ day: "numeric", month: "short", year: "numeric" });
export const month = day({ month: "short", year: "2-digit" });
export const when = (d: string) =>
  new Date(d).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
export const localToday = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
export const tone = (v: number | null | undefined) => (!v ? "" : v > 0 ? "up" : "down");
