import { useState } from "react";
import type { Row } from "../api";
import { DocumentForm } from "../forms";
import { DocumentTable } from "../tables";
import { Card, Empty, Load, Page, useApi } from "../ui";

export default function Documents() {
  const docs = useApi<Row[]>("documents/"), invs = useApi<Row[]>("investments/");
  const [adding, setAdding] = useState(false);
  return (
    <Page title="Documents" actions={<button className="primary" onClick={() => setAdding(true)}>Upload document</button>}>
      <Card><Load q={docs}>{(rows) => rows.length ? <DocumentTable rows={rows} /> : <Empty title="No documents yet">Keep statements, receipts and certificates next to the investments they belong to.</Empty>}</Load></Card>
      {adding && <DocumentForm investments={invs.data ?? []} onClose={() => setAdding(false)} />}
    </Page>
  );
}
