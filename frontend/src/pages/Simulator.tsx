import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Row } from "../api";
import { TwoLines } from "../charts";
import { money, share, signedMoney } from "../format";
import { Card, Empty, ErrorNote, Field, Load, Page, Stat, useApi } from "../ui";

export default function Simulator() {
  const summary = useApi("analytics/summary/"), meta = useApi("meta/");
  return (
    <Page title="Simulator">
      <p className="muted">Try out contributions, interest rates, market moves and a different mix. Nothing here changes your records.</p>
      <Load q={summary}>{(s: Row) => s.value > 0 ? <Form key={s.currency} s={s} classes={meta.data?.asset_classes ?? []} /> : <Card><Empty title="Add an investment first">The simulator starts from what you hold today.</Empty></Card>}</Load>
    </Page>
  );
}

function Form({ s, classes }: { s: Row; classes: Row[] }) {
  const held: Row[] = s.allocation.asset_class;
  const [years, setYears] = useState("10"), [lump, setLump] = useState("0"), [monthly, setMonthly] = useState("0");
  const [rebalance, setRebalance] = useState(false);
  const [rows, setRows] = useState<Row[]>(() => held.map((h) => ({ label: h.label, value: h.value, share: h.share, rate: "", shock: "0", weight: (h.share * 100).toFixed(1) })));
  const set = (label: string, k: string, v: string) => setRows(rows.map((r) => (r.label === label ? { ...r, [k]: v } : r)));
  const run = useMutation<Row, Error>({
    mutationFn: () => api("intelligence/scenario/", "POST", {
      months: Math.round(+years * 12), lump_sum: +lump, monthly_contribution: +monthly,
      assumptions: rows.map((r) => ({ label: r.label, annual_return_pct: +r.rate, shock_pct: +r.shock, target_weight_pct: rebalance ? +r.weight : null })),
    }),
  });
  const weights = rows.reduce((t, r) => t + +r.weight, 0);
  const unused = classes.filter((c) => c.value !== "custom" && !rows.some((r) => r.label === c.label));
  const end = run.data?.points.at(-1);
  return (
    <>
      <Card title="Assumptions">
        <form onSubmit={(e) => { e.preventDefault(); run.mutate(); }}>
          <div className="grid3">
            <Field label="Years"><input type="number" min="1" max="40" step="1" required value={years} onChange={(e) => setYears(e.target.value)} /></Field>
            <Field label={`Add now (${s.currency})`}><input type="number" min="0" required value={lump} onChange={(e) => setLump(e.target.value)} /></Field>
            <Field label={`Add every month (${s.currency})`}><input type="number" min="0" required value={monthly} onChange={(e) => setMonthly(e.target.value)} /></Field>
          </div>
          <label className="check"><input type="checkbox" checked={rebalance} onChange={(e) => setRebalance(e.target.checked)} /> Change the mix</label>
          <div className="scroll"><table className="inputs"><thead><tr><th>Type</th><th className="num">Now</th><th>Return a year (%)</th><th>Market move first (%)</th>{rebalance && <th>New share (%)</th>}</tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.label}><td>{r.label}</td><td className="num nowrap">{money(r.value, s.currency)} <small>{share(r.share)}</small></td>
                <td><input aria-label={`${r.label} return`} type="number" step="0.1" min="-100" max="200" required placeholder="e.g. 8" value={r.rate} onChange={(e) => set(r.label, "rate", e.target.value)} /></td>
                <td><input aria-label={`${r.label} market move`} type="number" step="1" min="-100" max="500" required value={r.shock} onChange={(e) => set(r.label, "shock", e.target.value)} /></td>
                {rebalance && <td><input aria-label={`${r.label} share`} type="number" step="0.1" min="0" max="100" required value={r.weight} onChange={(e) => set(r.label, "weight", e.target.value)} /></td>}</tr>))}</tbody></table></div>
          {rebalance && <div className="inline"><select aria-label="Add a type" value="" onChange={(e) => setRows([...rows, { label: e.target.value, value: 0, share: 0, rate: "", shock: "0", weight: "0" }])}><option value="">Add another type…</option>{unused.map((c) => <option key={c.value}>{c.label}</option>)}</select>
            <span className={Math.abs(weights - 100) > 0.1 ? "down" : "muted"}>Shares add up to {weights.toFixed(1)}%{Math.abs(weights - 100) > 0.1 && " and must reach 100%"}</span></div>}
          <ErrorNote error={run.error} />
          <div className="form-end"><button className="primary" disabled={run.isPending || (rebalance && Math.abs(weights - 100) > 0.1)}>Run simulation</button></div>
        </form>
      </Card>
      {run.data && end && <Card title={`After ${end.month / 12} years`}>
        <div className="stats">
          <Stat label="Your scenario" value={money(end.scenario, s.currency)} />
          <Stat label="No changes" value={money(end.baseline, s.currency)} note="Same returns, nothing added" />
          <Stat label="Difference" value={signedMoney(end.scenario - end.baseline, s.currency)} />
          <Stat label="You would add" value={money(run.data.added, s.currency)} />
        </div>
        <TwoLines data={run.data.points} x="month" a={["scenario", "Your scenario"]} b={["baseline", "No changes"]} currency={s.currency} tick={(m) => `Yr ${+(m / 12).toFixed(1)}`} title={(m) => (m === 0 ? "Start" : `Month ${m}`)} />
        <p className="muted small">A calculation from the steady returns you entered, not a forecast. Real returns vary, and tax, fees and inflation are not included.</p>
      </Card>}
    </>
  );
}
