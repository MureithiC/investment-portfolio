import { Link } from "react-router-dom";
import { api, type Row } from "../api";
import { when } from "../format";
import { Card, Empty, ErrorNote, Load, Page, useApi, useChange } from "../ui";

export default function Alerts() {
  const q = useApi("notifications/");
  const check = useChange(() => api("notifications/check/", "POST"));
  const read = useChange((id: number | null) => api(id ? `notifications/${id}/read/` : "notifications/read/", "POST"));
  return (
    <Page title="Alerts" actions={<>
      <button disabled={check.isPending} onClick={() => check.mutate()}>Check now</button>
      <button disabled={!q.data?.unread || read.isPending} onClick={() => read.mutate(null)}>Mark all read</button></>}>
      <ErrorNote error={check.error ?? read.error} />
      <Card><Load q={q}>{(d: Row) => d.items.length ? <ul className="alerts">{d.items.map((n: Row) => (
        <li key={n.id} className={n.read ? "" : "unread"}>
          <div><strong>{n.investment ? <Link to={`/investments/${n.investment}`}>{n.title}</Link> : n.title}</strong><p>{n.body}</p><small className="muted"><span className="cap">{n.kind}</span> · {when(n.created_at)}</small></div>
          {!n.read && <button className="link" onClick={() => read.mutate(n.id)}>Mark read</button>}
        </li>))}</ul> : <Empty title="No alerts">Price moves, maturity dates and milestones will show up here.</Empty>}</Load></Card>
      <p className="muted small">Checked every hour. <Link to="/settings">Change what you are alerted about</Link></p>
    </Page>
  );
}
