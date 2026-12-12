import { useState } from "react";
import { Link } from "react-router-dom";
import type { Row } from "../api";
import { GrowthChart, ReturnBars, ShareBars } from "../charts";
import { date, money, pct, signedMoney, tone } from "../format";
import { InvestmentForm } from "../forms";
import { Positions } from "../tables";
import { Card, Download, Empty, Load, Page, PortfolioPicker, Stat, Tabs, useApi } from "../ui";

export default function Overview() {
  const [pid, setPid] = useState("");
  const [months, setMonths] = useState<"6" | "12" | "36" | "120">("12");
  const [by, setBy] = useState<"asset_class" | "institution" | "currency">("asset_class");
  const [adding, setAdding] = useState(false);
  const scope = pid && `&portfolio=${pid}`;
  const summary = useApi(`analytics/summary/?${scope}`);
  const history = useApi(`analytics/history/?months=${months}${scope}`);
  const health = useApi(`intelligence/health/?${scope}`);

  return (
    <Page title="Overview" actions={<>
      <PortfolioPicker value={pid} onChange={setPid} />
      <Download path={`reports/portfolio/?type=pdf${scope}`} name="report.pdf">PDF report</Download>
      <Download path={`reports/portfolio/?type=xlsx${scope}`} name="report.xlsx">Excel</Download>
      <button className="primary" onClick={() => setAdding(true)}>Add investment</button>
    </>}>
      <Load q={summary}>{(s: Row) => !s.positions.length
        ? <Card><Empty title="Nothing here yet">Add your first investment to see its value, returns and allocation.</Empty></Card>
        : <>
          {s.unconverted.length > 0 && <div className="notice">Left out of totals because no exchange rate is available: {s.unconverted.map((u: Row) => `${u.name} (${u.currency})`).join(", ")}.</div>}
          <section className="hero">
            <div><span>Total value</span><strong>{money(s.value, s.currency)}</strong><small className={tone(s.total_gain)}>{signedMoney(s.total_gain, s.currency)} ({pct(s.return_pct)}) since you started</small></div>
            <div className="stats">
              <Stat label="Contributed" value={money(s.contributed, s.currency)} note={s.withdrawn > 0 && `${money(s.withdrawn, s.currency)} withdrawn`} />
              <Stat label="Unrealised gain" value={signedMoney(s.unrealised, s.currency)} tone={tone(s.unrealised)} />
              <Stat label="Realised gain" value={signedMoney(s.realised, s.currency)} tone={tone(s.realised)} />
              <Stat label="Dividends and interest" value={money(s.income, s.currency)} />
              <Stat label="Annualised return" value={pct(s.annualised_pct)} tone={tone(s.annualised_pct)} note={s.annualised_pct == null && "Needs 90 days of history"} />
              <Stat label="This month / this year" value={<><span className={tone(s.month_pct)}>{pct(s.month_pct)}</span> / <span className={tone(s.year_pct)}>{pct(s.year_pct)}</span></>} />
            </div>
          </section>
          <div className="cols">
            <Card title="Growth" aside={<Tabs label="Period" value={months} onChange={setMonths} items={[["6", "6M"], ["12", "1Y"], ["36", "3Y"], ["120", "Max"]]} />}>
              <Load q={history}>{(h: Row) => <GrowthChart points={h.points} currency={h.currency} />}</Load>
            </Card>
            <Card title="Allocation" aside={<Tabs label="Group by" value={by} onChange={setBy} items={[["asset_class", "Type"], ["institution", "Institution"], ["currency", "Currency"]]} />}>
              <ShareBars items={s.allocation[by]} currency={s.currency} />
            </Card>
            <Card title="Monthly returns"><Load q={history}>{(h: Row) => <>
              <ReturnBars points={h.points} />
              {h.annual.length > 0 && <p className="muted small">By year: {h.annual.map((a: Row) => `${a.year} ${pct(a.return_pct)}`).join(" · ")}</p>}
            </>}</Load></Card>
            <Card title="Worth a look" aside={<Link to="/insights">All insights</Link>}>
              <Load q={health}>{(h: Row) => h.insights.length ? <InsightList items={h.insights.slice(0, 4)} /> : <Empty title="Nothing needs attention" />}</Load>
            </Card>
          </div>
          <Card title="Holdings"><Positions rows={[...s.positions].sort((a, b) => (b.value_base ?? 0) - (a.value_base ?? 0))} base={s.currency} /></Card>
          <p className="muted small">As of {date(s.as_of)}. Returns exclude currency movements: past amounts are converted at the latest rate.</p>
        </>}</Load>
      {adding && <InvestmentForm onClose={() => setAdding(false)} />}
    </Page>
  );
}

const ICONS: Row = { warning: ["!", "Warning"], info: ["i", "Note"], good: ["✓", "Good"] };
export const InsightList = ({ items }: { items: Row[] }) => (
  <ul className="insights">{items.map((i) => (
    <li key={i.title}><span className={`dot ${i.severity}`} role="img" aria-label={ICONS[i.severity][1]}>{ICONS[i.severity][0]}</span>
      <div><strong>{i.investment ? <Link to={`/investments/${i.investment}`}>{i.title}</Link> : i.title}</strong><p>{i.detail}</p></div></li>))}</ul>
);
