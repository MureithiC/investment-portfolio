import { useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, refreshSession, setAccess, whenSignedOut, type Row } from "./api";

type Auth = {
  user: Row | null;
  setUser: (u: Row) => void;
  enter: (path: "login" | "register", body: Row) => Promise<void>;
  signOut: () => Promise<void>;
};
const Context = createContext<Auth>(null!);
export const useAuth = () => useContext(Context);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient();
  const [user, setUser] = useState<Row | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  const clear = () => { setAccess(""); setUser(null); queries.clear(); };
  const start = () => {
    setState("loading");
    refreshSession().then((u) => { setUser(u); setState("ready"); }, () => setState("error"));
  };
  useEffect(() => { whenSignedOut(clear); start(); }, []);

  if (state === "loading") return <div className="splash muted">Loading…</div>;
  if (state === "error")
    return <div className="splash"><p>The server is not responding.</p><button onClick={start}>Try again</button></div>;
  return (
    <Context.Provider value={{
      user, setUser,
      enter: async (path, body) => {
        const r = await api(`auth/${path}/`, "POST", body);
        queries.clear(); setAccess(r.access); setUser(r.user);
      },
      signOut: async () => { await api("auth/logout/", "POST"); clear(); },
    }}>{children}</Context.Provider>
  );
}
