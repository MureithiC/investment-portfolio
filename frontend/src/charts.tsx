import type { ReactNode } from "react";
import { Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Row } from "./api";
import { compact, date, money, month, pct, share } from "./format";

const axis = { tickLine: false, axisLine: false, tick: { fill: "var(--muted)", fontSize: 12 } } as const;

const Tip = ({ title, rows }: { title: string; rows: [string | null, string, string][] }) => (
  <div className="tip"><b>{title}</b>{rows.map(([color, label, value]) => (
    <div key={label}>{color && <i style={{ background: color }} />}<span>{label}</span><strong>{value}</strong></div>
  ))}</div>
);

const Table = ({ head, rows }: { head: string[]; rows: ReactNode[][] }) => (
  <details className="as-table"><summary>Show as table</summary><div className="scroll"><table>
    <thead><tr>{head.map((h, i) => <th key={h} className={i ? "num" : ""}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className={j ? "num" : ""}>{c}</td>)}</tr>)}</tbody>
  </table></div></details>
);

/** Two lines on one scale. `a` is the main series and gets the wash. */
export function TwoLines({ data, x, a, b, currency, tick, title }: {
  data: Row[]; x: string; a: [string, string]; b: [string, string]; currency: string;
  tick: (v: any) => string; title: (v: any) => string;
}) {
  return (
    <div>
      <div className="legend"><span><i style={{ background: "var(--s1)" }} />{a[1]}</span><span><i style={{ background: "var(--s2)" }} />{b[1]}</span></div>
      <ResponsiveContainer width="100%" height={260}>
        <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} accessibilityLayer>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey={x} tickFormatter={tick} minTickGap={36} {...axis} />
          <YAxis tickFormatter={compact} width={52} {...axis} />
          <Tooltip cursor={{ stroke: "var(--muted)" }} content={({ active, payload }: any) => active && payload?.length ? (
            <Tip title={title(payload[0].payload[x])} rows={[
              ["var(--s1)", a[1], money(payload[0].payload[a[0]], currency)],
              ["var(--s2)", b[1], money(payload[0].payload[b[0]], currency)],
            ]} />) : null} />
          <Area dataKey={a[0]} type="linear" stroke="var(--s1)" strokeWidth={2} fill="var(--s1)" fillOpacity={0.1} isAnimationActive={false} activeDot={{ r: 5, stroke: "var(--card)", strokeWidth: 2 }} />
          <Line dataKey={b[0]} type="linear" stroke="var(--s2)" strokeWidth={2} dot={false} isAnimationActive={false} activeDot={{ r: 5, stroke: "var(--card)", strokeWidth: 2 }} />
        </ComposedChart>
      </ResponsiveContainer>
      <Table head={["", a[1], b[1]]} rows={data.map((d) => [title(d[x]), money(d[a[0]], currency), money(d[b[0]], currency)])} />
    </div>
  );
}

export const GrowthChart = ({ points, currency }: { points: Row[]; currency: string }) => (
  <TwoLines data={points} x="date" a={["value", "Value"]} b={["net_invested", "Net invested"]} currency={currency} tick={month} title={date} />
);

export function ReturnBars({ points }: { points: Row[] }) {
  const data = points.filter((p) => p.return_pct != null);
  if (!data.length) return <p className="muted">Monthly returns appear once there is a full period to measure.</p>;
  return (
    <div>
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} accessibilityLayer>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="date" tickFormatter={month} minTickGap={24} {...axis} />
          <YAxis tickFormatter={(v) => `${+(v * 100).toFixed(1)}%`} width={52} {...axis} />
          <Tooltip cursor={{ fill: "var(--line)", opacity: 0.5 }} content={({ active, payload }: any) => active && payload?.length ? (
            <Tip title={`To ${date(payload[0].payload.date)}`} rows={[[null, "Return", pct(payload[0].payload.return_pct)]]} />) : null} />
          <ReferenceLine y={0} stroke="var(--muted)" />
          <Bar dataKey="return_pct" maxBarSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false}>
            {data.map((d) => <Cell key={d.date} fill={d.return_pct < 0 ? "var(--neg)" : "var(--s1)"} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <Table head={["Period ending", "Return"]} rows={data.map((d) => [date(d.date), pct(d.return_pct)])} />
    </div>
  );
}

/** Shares of a whole. One hue, because bar length already carries the amount. */
export const ShareBars = ({ items, currency }: { items: Row[]; currency: string }) => (
  <ul className="bars">{items.map((i) => (
    <li key={i.label} title={`${i.label}: ${money(i.value, currency)}`}>
      <span>{i.label}</span><span className="num">{money(i.value, currency)}</span><strong className="num">{share(i.share)}</strong>
      <div className="track"><div style={{ width: `${i.share * 100}%` }} /></div>
    </li>))}</ul>
);

/** Returns around a shared zero line. */
export function DivergingBars({ items }: { items: Row[] }) {
  const low = Math.min(0, ...items.map((i) => i.return_pct)), high = Math.max(0, ...items.map((i) => i.return_pct));
  const span = high - low || 1, zero = (-low / span) * 100;
  return (
    <ul className="diverging">{items.map((i) => {
      const w = (Math.abs(i.return_pct) / span) * 100, neg = i.return_pct < 0;
      return (
        <li key={i.id} title={`${i.name}: ${pct(i.return_pct)} since ${date(i.since)}`}>
          <span>{i.name}{i.partial && <small className="muted"> since {date(i.since)}</small>}</span>
          <div className="plot"><b style={{ left: `${zero}%` }} />
            <div className={neg ? "neg" : ""} style={{ left: `${neg ? zero - w : zero}%`, width: `${w}%` }} /></div>
          <strong className="num">{pct(i.return_pct)}</strong>
        </li>);
    })}</ul>
  );
}
