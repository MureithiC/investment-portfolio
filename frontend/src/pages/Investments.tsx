import { useState } from "react";
import { useNavigate } from "react-router-dom";
import type { Row } from "../api";
import { InvestmentForm } from "../forms";
import { Positions } from "../tables";
import { Card, Empty, Load, Page, PortfolioPicker, useApi } from "../ui";

export default function Investments() {
  const [pid, setPid] = useState(""), [text, setText] = useState(""), [adding, setAdding] = useState(false);
  const go = useNavigate();
  const q = useApi(`analytics/summary/?${pid && `portfolio=${pid}`}`);
  return (
    <Page title="Investments" actions={<>
      <input type="search" aria-label="Search investments" placeholder="Search" value={text} onChange={(e) => setText(e.target.value)} />
      <PortfolioPicker value={pid} onChange={setPid} />
      <button className="primary" onClick={() => setAdding(true)}>Add investment</button></>}>
      <Card><Load q={q}>{(s: Row) => {
        const rows = s.positions.filter((p: Row) => `${p.name} ${p.institution} ${p.asset_label}`.toLowerCase().includes(text.toLowerCase()));
        return rows.length ? <Positions rows={rows} base={s.currency} /> : <Empty title={text ? "No matches" : "No investments yet"} />;
      }}</Load></Card>
      {adding && <InvestmentForm onClose={() => setAdding(false)} onSaved={(i) => go(`/investments/${i.id}`)} />}
    </Page>
  );
}
