import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type Row } from "./api";
import { date, money, pct, quantity, signedMoney, tone } from "./format";
import { DocumentForm, TransactionForm } from "./forms";
import { Confirm, Download } from "./ui";

export const Positions = ({ rows, base }: { rows: Row[]; base: string }) => (
  <div className="scroll"><table>
    <thead><tr><th>Investment</th><th>Type</th><th className="num">Value ({base})</th><th className="num">Gain</th><th className="num">Return</th><th>Valued</th></tr></thead>
    <tbody>{rows.map((p) => (
      <tr key={p.id}>
        <td><Link to={`/investments/${p.id}`}>{p.name}</Link><small>{[p.institution, p.portfolio_name].filter(Boolean).join(" · ")}</small></td>
        <td>{p.asset_label}</td>
        <td className="num">{p.value_base == null ? "No rate" : money(p.value_base, "").trim()}{p.currency !== base && <small>{money(p.value, p.currency)}</small>}</td>
        <td className={`num ${tone(p.total_gain)}`}>{signedMoney(p.total_gain_base ?? p.total_gain, p.total_gain_base == null ? p.currency : "").replace(/\s/, "")}</td>
        <td className={`num ${tone(p.return_pct)}`}>{pct(p.return_pct)}</td>
        <td>{p.closed ? <span className="tag">Closed</span> : <>{p.valued_on ? date(p.valued_on) : "Never"}{p.stale && <span className="tag warn">Out of date</span>}</>}</td>
      </tr>))}</tbody>
  </table></div>
);

export function TransactionTable({ rows, investments, fixed }: { rows: Row[]; investments: Row[]; fixed?: Row }) {
  const [edit, setEdit] = useState<Row>(), [remove, setRemove] = useState<Row>(), [attach, setAttach] = useState<Row>();
  return (
    <>
      <div className="scroll"><table>
        <thead><tr><th>Date</th>{!fixed && <th>Investment</th>}<th>Type</th><th className="num">Units</th><th className="num">Amount</th><th>Notes</th><th /></tr></thead>
        <tbody>{rows.map((t) => (
          <tr key={t.id}>
            <td className="nowrap">{date(t.date)}</td>
            {!fixed && <td><Link to={`/investments/${t.investment}`}>{t.investment_name}</Link></td>}
            <td className="cap">{t.type}{t.reinvested && <small>Reinvested</small>}</td>
            <td className="num">{t.quantity ? quantity(t.quantity) : ""}</td>
            <td className="num nowrap">{money(t.amount, t.currency, 2)}</td>
            <td>{t.notes}</td>
            <td className="row-actions"><button className="link" onClick={() => setAttach(t)}>Receipt</button><button className="link" onClick={() => setEdit(t)}>Edit</button><button className="link" onClick={() => setRemove(t)}>Delete</button></td>
          </tr>))}</tbody>
      </table></div>
      {edit && <TransactionForm investments={investments} fixed={fixed} item={edit} onClose={() => setEdit(undefined)} />}
      {attach && <DocumentForm investments={investments} fixed={{ id: attach.investment }} transaction={attach} onClose={() => setAttach(undefined)} />}
      {remove && <Confirm title="Delete transaction?" text={`The ${remove.type} of ${money(remove.amount, remove.currency, 2)} on ${date(remove.date)} will be removed for good, and your figures recalculated.`} label="Delete" run={() => api(`transactions/${remove.id}/`, "DELETE")} onClose={() => setRemove(undefined)} />}
    </>
  );
}

export function DocumentTable({ rows, showInvestment = true }: { rows: Row[]; showInvestment?: boolean }) {
  const [remove, setRemove] = useState<Row>();
  return (
    <>
      <div className="scroll"><table>
        <thead><tr><th>Document</th><th>Type</th>{showInvestment && <th>Investment</th>}<th>Uploaded</th><th /></tr></thead>
        <tbody>{rows.map((d) => (
          <tr key={d.id}>
            <td>{d.title || d.filename}<small>{d.title && `${d.filename} · `}{Math.max(1, Math.round(d.size / 1024)).toLocaleString()} KB</small></td>
            <td className="cap">{d.kind}</td>{showInvestment && <td>{d.investment_name ?? "–"}</td>}<td className="nowrap">{date(d.uploaded_at)}</td>
            <td className="row-actions"><Download path={`documents/${d.id}/download/`} name={d.filename}>Download</Download><button className="link" onClick={() => setRemove(d)}>Delete</button></td>
          </tr>))}</tbody>
      </table></div>
      {remove && <Confirm title="Delete document?" text={`${remove.title || remove.filename} will be deleted for good.`} label="Delete" run={() => api(`documents/${remove.id}/`, "DELETE")} onClose={() => setRemove(undefined)} />}
    </>
  );
}
