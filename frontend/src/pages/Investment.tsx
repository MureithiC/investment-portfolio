import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Row } from "../api";
import { GrowthChart } from "../charts";
import { date, money, pct, quantity, signedMoney, tone } from "../format";
import { DocumentForm, InvestmentForm, TransactionForm, ValuationForm } from "../forms";
import { DocumentTable, TransactionTable } from "../tables";
import { Card, Confirm, Download, Empty, Load, Page, Stat, useApi, useChange } from "../ui";

export default function Investment() {
  const { id } = useParams();
  const go = useNavigate();
  const inv = useApi<Row>(`investments/${id}/`), pos = useApi<Row>(`investments/${id}/position/`);
  const txs = useApi<Row[]>(`transactions/?investment=${id}`), vals = useApi<Row[]>(`valuations/?investment=${id}`), docs = useApi<Row[]>(`documents/?investment=${id}`);
  const [open, setOpen] = useState<"" | "tx" | "value" | "doc" | "edit" | "delete">("");
  const dropValue = useChange((v: number) => api(`valuations/${v}/`, "DELETE"));
  const close = () => setOpen("");

  return <Load q={inv}>{(i) => (
    <Page title={i.name} actions={<>
      <Download path={`reports/statement/${id}/?type=pdf`} name="statement.pdf">Statement PDF</Download>
      <Download path={`reports/statement/${id}/?type=xlsx`} name="statement.xlsx">Excel</Download>
      <button onClick={() => setOpen("edit")}>Edit</button><button onClick={() => setOpen("delete")}>Delete</button>
      {(i.price_source === "manual" || ["cost", "manual"].includes(pos.data?.valued_by)) && <button onClick={() => setOpen("value")}>{i.method === "units" ? "Update price" : "Update value"}</button>}
      <button className="primary" onClick={() => setOpen("tx")}>Record transaction</button></>}>
      <Load q={pos}>{(p) => <>
        <p className="muted">{[p.asset_label, p.institution, p.portfolio_name, i.interest_rate && `${i.interest_rate}% a year`, i.maturity_date && `Matures ${date(i.maturity_date)}`].filter(Boolean).join(" · ")}</p>
        <section className="hero">
          <div><span>Current value</span><strong>{money(p.value, i.currency, i.method === "units" ? 2 : 0)}</strong>
            <small>{p.price != null && `${quantity(p.units)} units at ${money(p.price, i.currency, 2)}. `}
              {p.valued_by === "cost" ? "Based on what you paid" : `${p.valued_by === "manual" ? "Entered by you" : p.valued_by}, ${date(p.valued_on)}`}{p.stale && <span className="tag warn">Out of date</span>}</small></div>
          <div className="stats">
            <Stat label="Contributed" value={money(p.contributed, i.currency)} note={p.withdrawn > 0 && `${money(p.withdrawn, i.currency)} withdrawn`} />
            <Stat label="Total gain" value={signedMoney(p.total_gain, i.currency)} tone={tone(p.total_gain)} note={pct(p.return_pct)} />
            <Stat label="Unrealised" value={signedMoney(p.unrealised, i.currency)} tone={tone(p.unrealised)} />
            <Stat label="Realised" value={signedMoney(p.realised, i.currency)} tone={tone(p.realised)} />
            <Stat label="Dividends and interest" value={money(p.income, i.currency)} note={p.fees > 0 && `${money(p.fees, i.currency)} in fees`} />
            <Stat label="Annualised return" value={pct(p.annualised_pct)} tone={tone(p.annualised_pct)} note={p.annualised_pct == null && "Needs 90 days of history"} />
          </div>
        </section>
        {p.points.length > 0 && <Card title={i.currency === p.base_currency ? "Value over time" : `Value over time, in ${p.base_currency}`}><GrowthChart points={p.points} currency={p.base_currency} /></Card>}
      </>}</Load>
      <Card title="Transactions"><Load q={txs}>{(rows) => rows.length ? <TransactionTable rows={rows} investments={[i]} fixed={i} /> : <Empty title="No transactions yet">Record what you put in to start measuring returns.</Empty>}</Load></Card>
      <div className="cols">
        <Card title={i.method === "units" ? "Recorded prices" : "Recorded values"}><Load q={vals}>{(rows) => rows.length ? <div className="scroll short"><table><tbody>{rows.map((v) => (
          <tr key={v.id}><td>{date(v.date)}</td><td className="cap">{v.source}</td><td className="num">{money(v.value, i.currency, 2)}</td><td className="row-actions"><button className="link" disabled={dropValue.isPending} onClick={() => dropValue.mutate(v.id)}>Remove</button></td></tr>))}</tbody></table></div> : <Empty title="None recorded" />}</Load></Card>
        <Card title="Documents" aside={<button onClick={() => setOpen("doc")}>Upload</button>}><Load q={docs}>{(rows) => rows.length ? <DocumentTable rows={rows} showInvestment={false} /> : <Empty title="No documents" />}</Load></Card>
      </div>
      <p><Link to="/investments">Back to investments</Link></p>
      {open === "tx" && <TransactionForm investments={[i]} fixed={i} onClose={close} />}
      {open === "value" && <ValuationForm inv={i} onClose={close} />}
      {open === "doc" && <DocumentForm investments={[i]} fixed={i} onClose={close} />}
      {open === "edit" && <InvestmentForm item={i} locked={!!txs.data?.length} onClose={close} />}
      {open === "delete" && <Confirm title={`Delete ${i.name}?`} text="Its transactions and recorded values will be deleted for good. Uploaded documents are kept." label="Delete investment" run={async () => { await api(`investments/${id}/`, "DELETE"); go("/investments"); }} onClose={close} />}
    </Page>)}</Load>;
}
