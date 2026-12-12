import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, type Row } from "./api";
import { useAuth } from "./auth";
import { localToday } from "./format";
import { Dialog, ErrorNote, Field, FormEnd, Options, useApi, useChange, values } from "./ui";

const UNIT_CLASSES = ["stock_local", "stock_intl", "crypto"];

export function PortfolioForm({ item, onClose }: { item?: Row; onClose: () => void }) {
  const meta = useApi("meta/");
  const save = useChange((b: Row) => api(item ? `portfolios/${item.id}/` : "portfolios/", item ? "PATCH" : "POST", b), onClose);
  if (!meta.data) return null;
  return (
    <Dialog title={item ? "Edit portfolio" : "New portfolio"} onClose={onClose}>
      <form onSubmit={(e) => save.mutate(values(e))}>
        <Field label="Name"><input name="name" required maxLength={120} defaultValue={item?.name} autoFocus /></Field>
        <Field label="Purpose"><select name="category" defaultValue={item?.category ?? "general"}><Options items={meta.data.portfolio_categories} /></select></Field>
        <Field label="Description (optional)"><textarea name="description" rows={2} maxLength={1000} defaultValue={item?.description} /></Field>
        <ErrorNote error={save.error} />
        <FormEnd busy={save.isPending} label="Save" onCancel={onClose} />
      </form>
    </Dialog>
  );
}

function CoinPicker({ value, onPick }: { value: string; onPick: (symbol: string) => void }) {
  const [text, setText] = useState(value);
  const [query, setQuery] = useState("");
  useEffect(() => { const t = setTimeout(() => setQuery(text.trim()), 400); return () => clearTimeout(t); }, [text]);
  const found = useQuery<Row[]>({ queryKey: ["coins", query], queryFn: () => api(`market/search/?q=${encodeURIComponent(query)}`), enabled: query.length > 1 && query !== value });
  return (
    <>
      <Field label="Coin" hint={value ? `Linked to CoinGecko: ${value}` : "Search, then choose the exact coin."} error={found.error?.message}>
        <input value={text} onChange={(e) => { setText(e.target.value); onPick(""); }} placeholder="Bitcoin" />
      </Field>
      {!value && found.data && <div className="choices">{found.data.map((c) => <button type="button" key={c.symbol} onClick={() => { setText(c.symbol); onPick(c.symbol); }}>{c.name}</button>)}{!found.data.length && <span className="muted">No matches</span>}</div>}
    </>
  );
}

export function InvestmentForm({ item, locked = false, onClose, onSaved }: { item?: Row; locked?: boolean; onClose: () => void; onSaved?: (i: Row) => void }) {
  const { user } = useAuth();
  const meta = useApi("meta/");
  const portfolios = useApi<Row[]>("portfolios/");
  const [cls, setCls] = useState<string>(item?.asset_class ?? "mmf");
  const [method, setMethod] = useState<string>(item?.method ?? "balance");
  const [auto, setAuto] = useState(item?.price_source === "market");
  const [symbol, setSymbol] = useState<string>(item?.symbol ?? "");
  const [currency, setCurrency] = useState<string>(item?.currency ?? user!.base_currency);
  const canAuto = cls === "crypto" || cls === "stock_intl";
  const automatic = canAuto && auto;

  const save = useChange(async (form: Row) => {
    const { o_date, o_amount, o_quantity, new_portfolio, ...rest } = form;
    if (automatic && !symbol) throw new Error(cls === "crypto" ? "Choose a coin from the list." : "Enter the ticker.");
    const body: Row = { ...rest, method: automatic ? "units" : method, currency, price_source: automatic ? "market" : "manual", symbol: automatic ? symbol : "" };
    if (!item && o_amount) body.opening = { date: o_date, amount: o_amount, quantity: o_quantity ?? null };
    if (new_portfolio) body.portfolio = (await api("portfolios/", "POST", { name: new_portfolio })).id;
    return api(item ? `investments/${item.id}/` : "investments/", item ? "PATCH" : "POST", body);
  }, (r) => { onClose(); onSaved?.(r); });

  function changeClass(v: string) {
    setCls(v);
    if (item) return;
    setMethod(UNIT_CLASSES.includes(v) ? "units" : "balance");
    const market = v === "crypto";
    setAuto(market); setSymbol("");
    setCurrency(market || v === "stock_intl" ? "USD" : user!.base_currency);
  }

  if (!meta.data || !portfolios.data) return null;
  const units = automatic || method === "units";
  const currencies: string[] = automatic ? (cls === "crypto" ? ["USD", "EUR", "GBP"] : ["USD"]) : meta.data.currencies;
  return (
    <Dialog title={item ? "Edit investment" : "Add investment"} onClose={onClose}>
      <form onSubmit={(e) => save.mutate(values(e))}>
        <div className="grid2">
          <Field label="Name"><input name="name" required maxLength={160} defaultValue={item?.name} autoFocus /></Field>
          <Field label="Type"><select name="asset_class" value={cls} onChange={(e) => changeClass(e.target.value)}><Options items={meta.data.asset_classes} /></select></Field>
          {cls === "custom" && <Field label="Custom category"><input name="custom_category" required maxLength={80} defaultValue={item?.custom_category} /></Field>}
          <Field label="Institution (optional)"><input name="institution" maxLength={120} defaultValue={item?.institution} /></Field>
          {portfolios.data.length
            ? <Field label="Portfolio"><select name="portfolio" defaultValue={item?.portfolio}>{portfolios.data.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field>
            : <Field label="Portfolio name"><input name="new_portfolio" required defaultValue="My portfolio" /></Field>}
          <Field label="Currency"><select value={currencies.includes(currency) ? currency : "USD"} disabled={locked} onChange={(e) => setCurrency(e.target.value)}>{currencies.map((c) => <option key={c}>{c}</option>)}</select></Field>
        </div>
        {canAuto && <label className="check"><input type="checkbox" checked={auto} disabled={locked && method !== "units"} onChange={(e) => { setAuto(e.target.checked); if (e.target.checked && !locked) setCurrency("USD"); }} /> Update the price automatically</label>}
        {automatic && cls === "crypto" && <CoinPicker value={symbol} onPick={setSymbol} />}
        {automatic && cls === "stock_intl" && <Field label="US ticker" hint="US-listed stocks, updated daily. Needs an Alpha Vantage key."><input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} placeholder="AAPL" /></Field>}
        {!automatic && <Field label="How do you track its value?" hint={locked ? "Fixed once transactions are recorded." : undefined}>
          <select value={method} disabled={locked} onChange={(e) => setMethod(e.target.value)}><option value="balance">By balance, from statements or estimates</option><option value="units">By units held and price per unit</option></select></Field>}
        {!item && <fieldset><legend>Opening investment (optional)</legend><div className="grid3">
          <Field label="Date"><input name="o_date" type="date" required max={localToday()} defaultValue={localToday()} /></Field>
          <Field label={`Amount (${currency})`}><input name="o_amount" type="number" min="0.01" step="0.01" /></Field>
          {units && <Field label="Units bought"><input name="o_quantity" type="number" min="0" step="any" /></Field>}
        </div></fieldset>}
        <details open={!!(item?.interest_rate || item?.maturity_date || item?.notes)}><summary>More details</summary><div className="grid2">
          <Field label="Interest rate (% a year)"><input name="interest_rate" type="number" min="0" max="200" step="0.001" defaultValue={item?.interest_rate ?? ""} /></Field>
          <Field label="Maturity date"><input name="maturity_date" type="date" defaultValue={item?.maturity_date ?? ""} /></Field>
          {automatic && <Field label="Price alert at (%)" hint="Blank uses your general setting."><input name="price_alert_pct" type="number" min="1" max="100" step="0.1" defaultValue={item?.price_alert_pct ?? ""} /></Field>}
        </div><Field label="Notes"><textarea name="notes" rows={2} maxLength={4000} defaultValue={item?.notes} /></Field></details>
        <ErrorNote error={save.error} />
        <FormEnd busy={save.isPending} label={item ? "Save" : "Add investment"} onCancel={onClose} />
      </form>
    </Dialog>
  );
}

const TYPE_HINTS: Row = {
  fee: "Only fees paid separately. Charges already taken off your balance are counted in its value.",
  withdrawal: "What you received.",
};

export function TransactionForm({ investments, item, fixed, onClose }: { investments: Row[]; item?: Row; fixed?: Row; onClose: () => void }) {
  const meta = useApi("meta/");
  const [id, setId] = useState<number>(item?.investment ?? fixed?.id ?? investments[0]?.id);
  const [type, setType] = useState<string>(item?.type ?? "contribution");
  const [reinvested, setReinvested] = useState<boolean>(item?.reinvested ?? false);
  const save = useChange((b: Row) => api(item ? `transactions/${item.id}/` : "transactions/", item ? "PATCH" : "POST", { ...b, investment: id }), onClose);
  const inv = fixed ?? investments.find((i) => i.id === id);
  if (!meta.data || !inv) return null;
  const income = type === "dividend" || type === "interest";
  const units = inv.method === "units" && (type === "contribution" || type === "withdrawal" || (income && reinvested));
  return (
    <Dialog title={item ? "Edit transaction" : "Record transaction"} onClose={onClose}>
      <form onSubmit={(e) => save.mutate(values(e))}>
        {!fixed && <Field label="Investment"><select value={id} disabled={!!item} onChange={(e) => setId(+e.target.value)}>{investments.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select></Field>}
        <div className="grid2">
          <Field label="Type" hint={TYPE_HINTS[type]}><select name="type" value={type} onChange={(e) => setType(e.target.value)}><Options items={meta.data.transaction_types} /></select></Field>
          <Field label="Date"><input name="date" type="date" required max={localToday()} defaultValue={item?.date ?? localToday()} /></Field>
          <Field label={`Amount (${inv.currency})`}><input name="amount" type="number" min="0.01" step="0.01" required defaultValue={item?.amount} autoFocus /></Field>
          {units && <Field label="Units"><input name="quantity" type="number" min="0" step="any" required defaultValue={item?.quantity ?? ""} /></Field>}
        </div>
        {income && <label className="check"><input name="reinvested" type="checkbox" checked={reinvested} onChange={(e) => setReinvested(e.target.checked)} /> Stayed in the investment (reinvested)</label>}
        <Field label="Notes (optional)"><input name="notes" maxLength={500} defaultValue={item?.notes} /></Field>
        <ErrorNote error={save.error} />
        <FormEnd busy={save.isPending} label="Save" onCancel={onClose} />
      </form>
    </Dialog>
  );
}

export function ValuationForm({ inv, onClose }: { inv: Row; onClose: () => void }) {
  const meta = useApi("meta/");
  const save = useChange((b: Row) => api("valuations/", "POST", { ...b, investment: inv.id }), onClose);
  if (!meta.data) return null;
  const units = inv.method === "units";
  return (
    <Dialog title={units ? "Update price" : "Update value"} onClose={onClose}>
      <form onSubmit={(e) => save.mutate(values(e))}>
        <div className="grid2">
          <Field label={units ? `Price per unit (${inv.currency})` : `Total value (${inv.currency})`}><input name="value" type="number" min="0" step="any" required autoFocus /></Field>
          <Field label="As of"><input name="date" type="date" required max={localToday()} defaultValue={localToday()} /></Field>
        </div>
        <Field label="Where is this from?"><select name="source"><Options items={meta.data.valuation_sources} /></select></Field>
        {!units && <p className="muted small">Enter the closing balance, including any deposits or withdrawals made that day.</p>}
        <ErrorNote error={save.error} />
        <FormEnd busy={save.isPending} label="Save" onCancel={onClose} />
      </form>
    </Dialog>
  );
}

export function DocumentForm({ investments, fixed, transaction, onClose }: { investments: Row[]; fixed?: Row; transaction?: Row; onClose: () => void }) {
  const meta = useApi("meta/");
  const save = useChange((f: FormData) => api("documents/", "POST", f), onClose);
  if (!meta.data) return null;
  return (
    <Dialog title={transaction ? "Attach receipt" : "Upload document"} onClose={onClose}>
      <form onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        if (fixed) f.set("investment", fixed.id);
        if (transaction) f.set("transaction", transaction.id);
        save.mutate(f);
      }}>
        <Field label="File" hint="PDF, image, Excel, Word or CSV, up to 10 MB"><input name="file" type="file" required accept=".pdf,.png,.jpg,.jpeg,.xlsx,.docx,.csv" /></Field>
        <div className="grid2">
          <Field label="Type"><select name="kind" defaultValue={transaction ? "receipt" : "statement"}><Options items={meta.data.document_kinds} /></select></Field>
          {!fixed && <Field label="Investment"><select name="investment"><option value="">Not linked</option>{investments.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select></Field>}
        </div>
        <Field label="Title (optional)"><input name="title" maxLength={200} /></Field>
        <ErrorNote error={save.error} />
        <FormEnd busy={save.isPending} label="Upload" onCancel={onClose} />
      </form>
    </Dialog>
  );
}
