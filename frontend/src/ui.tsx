import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { useEffect, useId, useRef, type FormEvent, type ReactNode } from "react";
import { api, ApiError, download, type Row } from "./api";

export const useApi = <T = any,>(path: string, enabled = true) =>
  useQuery<T>({ queryKey: [path], queryFn: () => api<T>(path), enabled, placeholderData: (p: any) => p });

/** Runs a change, then refreshes everything on screen: most figures depend on each other. */
export function useChange<V = void>(fn: (v: V) => Promise<any>, done?: (result: any) => void) {
  const queries = useQueryClient();
  return useMutation<any, ApiError, V>({
    mutationFn: fn,
    onSuccess: (r) => { queries.invalidateQueries(); done?.(r); },
  });
}

export function Load<T>({ q, children }: { q: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  if (q.data !== undefined) return <>{children(q.data)}</>;
  if (q.error) return <div className="notice error" role="alert">{q.error.message} <button className="link" onClick={() => q.refetch()}>Try again</button></div>;
  return <div className="skeleton" aria-label="Loading" />;
}

export const ErrorNote = ({ error }: { error: Error | null }) =>
  error ? <div className="notice error" role="alert">{error.message}</div> : null;

export const Page = ({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) => (
  <>
    <header className="page-head"><h1>{title}</h1><div className="actions">{actions}</div></header>
    {children}
  </>
);

export const Card = ({ title, aside, children, className = "" }: { title?: string; aside?: ReactNode; children: ReactNode; className?: string }) => (
  <section className={`card ${className}`}>
    {title && <header><h2>{title}</h2>{aside}</header>}
    {children}
  </section>
);

export const Stat = ({ label, value, note, tone = "" }: { label: string; value: ReactNode; note?: ReactNode; tone?: string }) => (
  <div className="stat"><span>{label}</span><strong className={tone}>{value}</strong>{note && <small>{note}</small>}</div>
);

export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => (
  <div className="empty"><strong>{title}</strong>{children && <div>{children}</div>}</div>
);

export function Field({ label, hint, error, children }: { label: string; hint?: ReactNode; error?: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}{error && <small className="error-text">{error}</small>}</label>;
}

export const Options = ({ items }: { items: Row[] }) => items.map((o) => <option key={o.value} value={o.value}>{o.label}</option>);

/** Reads a form: empty inputs become null and number inputs stay exact strings. */
export function values(e: FormEvent<HTMLFormElement>): Row {
  e.preventDefault();
  const out: Row = {};
  for (const el of Array.from(e.currentTarget.elements) as HTMLInputElement[]) {
    if (!el.name || el.disabled) continue;
    if (el.type === "checkbox") out[el.name] = el.checked;
    else if (el.type === "number" || el.type === "date") out[el.name] = el.value || null;
    else out[el.name] = el.type === "password" ? el.value : el.value.trim();
  }
  return out;
}

export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} aria-labelledby={id} onClose={onClose} onCancel={(e) => { e.preventDefault(); onClose(); }}>
      <header><h2 id={id}>{title}</h2><button className="icon" aria-label="Close" onClick={onClose}>×</button></header>
      {children}
    </dialog>
  );
}

export const FormEnd = ({ busy, label, onCancel }: { busy: boolean; label: string; onCancel: () => void }) => (
  <div className="form-end"><button type="button" onClick={onCancel}>Cancel</button><button className="primary" disabled={busy}>{busy ? "Saving…" : label}</button></div>
);

export function Confirm({ title, text, label, run, onClose }: { title: string; text: string; label: string; run: () => Promise<any>; onClose: () => void }) {
  const change = useChange(run, onClose);
  return (
    <Dialog title={title} onClose={onClose}>
      <p>{text}</p>
      <ErrorNote error={change.error} />
      <div className="form-end"><button onClick={onClose}>Cancel</button><button className="danger" disabled={change.isPending} onClick={() => change.mutate()}>{label}</button></div>
    </Dialog>
  );
}

export function Download({ path, name, children }: { path: string; name: string; children: ReactNode }) {
  const m = useMutation<void, Error>({ mutationFn: () => download(path, name) });
  return <button onClick={() => m.mutate()} disabled={m.isPending} title={m.error?.message}>{m.error ? "Failed, retry" : children}</button>;
}

export function Tabs<T extends string>({ value, onChange, items, label }: { value: T; onChange: (v: T) => void; items: [T, string][]; label: string }) {
  return <div className="tabs" role="group" aria-label={label}>{items.map(([v, text]) => <button key={v} aria-pressed={v === value} onClick={() => onChange(v)}>{text}</button>)}</div>;
}

export function PortfolioPicker({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { data } = useApi<Row[]>("portfolios/");
  if (!data || data.length < 2) return null;
  return (
    <select aria-label="Portfolio" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">All portfolios</option>
      {data.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
    </select>
  );
}
