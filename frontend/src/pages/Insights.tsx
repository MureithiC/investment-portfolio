import { useState } from "react";
import type { Row } from "../api";
import { DivergingBars } from "../charts";
import { share } from "../format";
import { Card, Empty, Load, Page, PortfolioPicker, Tabs, useApi } from "../ui";
import { InsightList } from "./Overview";

const STATUS: Row = { good: "Within limit", warning: "Above limit" };

export default function Insights() {
  const [pid, setPid] = useState("");
  const [period, setPeriod] = useState<"1m" | "3m" | "6m" | "1y" | "all">("1y");
  const health = useApi(`intelligence/health/?${pid && `portfolio=${pid}`}`);
  const perf = useApi<Row[]>(`analytics/performance/?period=${period}${pid && `&portfolio=${pid}`}`);
  return (
    <Page title="Insights" actions={<PortfolioPicker value={pid} onChange={setPid} />}>
      <Load q={health}>{(h: Row) => !h.checks.length ? <Card><Empty title="Nothing to analyse yet">Insights appear once you have an investment with a value.</Empty></Card> : <>
        <div className="cols">
          <Card title="Portfolio health">
            <p>You have {h.holdings} {h.holdings === 1 ? "holding" : "holdings"}. Because some are much larger than others, your money is spread as if across <strong>{h.effective_holdings.toFixed(1)}</strong> equal ones.</p>
            <ul className="checks">{h.checks.map((c: Row) => (
              <li key={c.name}>
                <div><strong>{c.name}</strong>{STATUS[c.status] && <span className={`tag ${c.status === "warning" ? "warn" : "ok"}`}>{STATUS[c.status]}</span>}</div><span className="num">{share(c.value)}</span>
                <div className="track"><div style={{ width: `${c.value * 100}%` }} />{c.limit && <i style={{ left: `${c.limit * 100}%` }} title={`Your limit: ${share(c.limit)}`} />}</div>
                <p>{c.detail}{c.limit && ` Your limit is ${share(c.limit)}.`}</p>
              </li>))}</ul>
          </Card>
          <Card title="Observations">{h.insights.length ? <InsightList items={h.insights} /> : <Empty title="Nothing needs attention" />}</Card>
        </div>
        <Card title="Performance by investment" aside={<Tabs label="Period" value={period} onChange={setPeriod} items={[["1m", "1M"], ["3m", "3M"], ["6m", "6M"], ["1y", "1Y"], ["all", "All"]]} />}>
          <Load q={perf}>{(rows) => rows.length ? <DivergingBars items={rows} /> : <Empty title="Not enough history" />}</Load>
          <p className="muted small">Total return over the period, adjusted for when money went in and out. Investments without a fresh value show little or no change.</p>
        </Card>
      </>}</Load>
      <p className="muted small">These are observations from your records, not financial advice.</p>
    </Page>
  );
}
