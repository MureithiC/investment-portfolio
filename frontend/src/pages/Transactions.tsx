import { useState } from "react";
import type { Row } from "../api";
import { TransactionForm } from "../forms";
import { TransactionTable } from "../tables";
import { Card, Empty, Load, Options, Page, useApi } from "../ui";

export default function Transactions() {
  const [type, setType] = useState(""), [inv, setInv] = useState(""), [adding, setAdding] = useState(false);
  const txs = useApi<Row[]>("transactions/"), invs = useApi<Row[]>("investments/"), meta = useApi("meta/");
  return (
    <Page title="Transactions" actions={<>
      <select aria-label="Type" value={type} onChange={(e) => setType(e.target.value)}><option value="">All types</option><Options items={meta.data?.transaction_types ?? []} /></select>
      <select aria-label="Investment" value={inv} onChange={(e) => setInv(e.target.value)}><option value="">All investments</option>{invs.data?.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select>
      <button className="primary" disabled={!invs.data?.length} onClick={() => setAdding(true)}>Record transaction</button></>}>
      <Card><Load q={txs}>{(all) => {
        const rows = all.filter((t) => (!type || t.type === type) && (!inv || t.investment === +inv));
        return rows.length ? <TransactionTable rows={rows} investments={invs.data ?? []} /> : <Empty title={all.length ? "No matches" : "No transactions yet"} />;
      }}</Load></Card>
      {adding && <TransactionForm investments={invs.data ?? []} onClose={() => setAdding(false)} />}
    </Page>
  );
}
