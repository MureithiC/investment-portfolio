import { useState } from "react";
import { api, type Row } from "../api";
import { useAuth } from "../auth";
import { date, when } from "../format";
import { PortfolioForm } from "../forms";
import { Card, Confirm, Empty, ErrorNote, Field, Load, Page, useApi, useChange, values } from "../ui";

export default function Settings() {
  const { user, setUser } = useAuth();
  const meta = useApi("meta/"), portfolios = useApi<Row[]>("portfolios/"), market = useApi("market/status/");
  const [edit, setEdit] = useState<Row | null>(null), [remove, setRemove] = useState<Row | null>(null);
  const save = useChange((b: Row) => api("auth/me/", "PATCH", b), setUser);
  const refresh = useChange(() => api("market/refresh/", "POST"));
  const u = user!;
  const toggle = (name: string, label: string) => <label className="check"><input type="checkbox" name={name} defaultChecked={u[name]} /> {label}</label>;
  return (
    <Page title="Settings">
      <form className="cols" onSubmit={(e) => save.mutate(values(e))}>
        <Card title="Profile">
          <Field label="Name"><input name="name" maxLength={120} defaultValue={u.name} /></Field>
          <Field label="Email"><input value={u.email} disabled /></Field>
          <Field label="Base currency" hint="Totals are converted to this.">{meta.data ? <select name="base_currency" defaultValue={u.base_currency}>{meta.data.currencies.map((c: string) => <option key={c}>{c}</option>)}</select> : <input disabled value={u.base_currency} />}</Field>
          <Field label="Concentration limit (%)" hint="Flag any investment, type or institution holding more than this."><input name="concentration_pct" type="number" min="1" max="100" step="0.1" required defaultValue={u.concentration_pct} /></Field>
        </Card>
        <Card title="Alerts">
          {toggle("price_alerts", "Price moves")}<Field label="Alert when a price moves by (%) in a day"><input name="price_move_pct" type="number" min="1" max="100" step="0.1" required defaultValue={u.price_move_pct} /></Field>
          {toggle("maturity_alerts", "Maturity reminders")}<Field label="Days before maturity"><input name="maturity_days" type="number" min="1" max="365" required defaultValue={u.maturity_days} /></Field>
          {toggle("performance_alerts", "Performance drops")}<Field label="Alert when down by (%) over 30 days"><input name="performance_drop_pct" type="number" min="1" max="100" step="0.1" required defaultValue={u.performance_drop_pct} /></Field>
          {toggle("milestone_alerts", "Value milestones")}
        </Card>
        <div className="wide inline"><button className="primary" disabled={save.isPending}>Save settings</button>{save.isSuccess && <span role="status">Saved</span>}<ErrorNote error={save.error} /></div>
      </form>
      <Card title="Portfolios" aside={<button onClick={() => setEdit({})}>New portfolio</button>}>
        <Load q={portfolios}>{(rows) => rows.length ? <div className="scroll"><table><tbody>{rows.map((p) => (
          <tr key={p.id}><td><strong>{p.name}</strong><small>{p.description}</small></td><td className="cap">{p.category}</td><td className="row-actions"><button className="link" onClick={() => setEdit(p)}>Edit</button><button className="link" onClick={() => setRemove(p)}>Delete</button></td></tr>))}</tbody></table></div> : <Empty title="No portfolios yet" />}</Load>
      </Card>
      <Card title="Market data" aside={<button disabled={refresh.isPending} onClick={() => refresh.mutate()}>{refresh.isPending ? "Updating…" : "Update now"}</button>}>
        <ErrorNote error={refresh.error} />
        <Load q={market}>{(m: Row) => <>
          {!m.stocks_enabled && <p className="notice">Automatic stock prices are off. Add a free Alpha Vantage key as ALPHA_VANTAGE_API_KEY in the .env file to turn them on.</p>}
          <div className="scroll"><table><thead><tr><th>Item</th><th className="num">Latest</th><th>Source</th><th>Data date</th></tr></thead><tbody>
            {m.instruments.map((i: Row) => <tr key={i.investment}><td>{i.name}<small>{i.symbol}</small></td><td className="num">{i.price ? `${i.currency} ${i.price.toLocaleString("en", { maximumFractionDigits: 6 })}` : "No price yet"}</td><td>{i.source ?? "–"}</td><td>{date(i.date)}{i.fetched_at && <small>Fetched {when(i.fetched_at)}</small>}</td></tr>)}
            {m.rates.map((r: Row) => <tr key={r.currency}><td>1 {r.currency}</td><td className="num">{r.rate ? `${m.base_currency} ${r.rate.toLocaleString("en", { maximumFractionDigits: 4 })}` : "No rate yet"}</td><td>{r.source}</td><td>{date(r.date)}</td></tr>)}
          </tbody></table></div></>}</Load>
        <p className="muted small">Crypto updates every 30 minutes, exchange rates every 6 hours and stocks daily. Exchange rates by <a href="https://www.exchangerate-api.com" target="_blank" rel="noreferrer">ExchangeRate-API</a>, crypto prices by <a href="https://www.coingecko.com" target="_blank" rel="noreferrer">CoinGecko</a>.</p>
      </Card>
      {edit && <PortfolioForm item={edit.id ? edit : undefined} onClose={() => setEdit(null)} />}
      {remove && <Confirm title={`Delete ${remove.name}?`} text="Every investment in it, with all transactions and values, will be deleted for good." label="Delete portfolio" run={() => api(`portfolios/${remove.id}/`, "DELETE")} onClose={() => setRemove(null)} />}
    </Page>
  );
}
