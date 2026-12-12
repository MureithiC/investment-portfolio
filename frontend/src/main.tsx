import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { ApiError } from "./api";
import { AuthProvider, useAuth } from "./auth";
import Alerts from "./pages/Alerts";
import Assistant from "./pages/Assistant";
import Documents from "./pages/Documents";
import Insights from "./pages/Insights";
import Investment from "./pages/Investment";
import Investments from "./pages/Investments";
import Overview from "./pages/Overview";
import Settings from "./pages/Settings";
import SignIn from "./pages/SignIn";
import Simulator from "./pages/Simulator";
import Transactions from "./pages/Transactions";
import "./styles.css";
import { useApi } from "./ui";

const client = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: (n, e) => n < 1 && !(e instanceof ApiError && e.status >= 400 && e.status < 500) } },
});

const links = [
  ["/", "Overview"], ["/investments", "Investments"], ["/transactions", "Transactions"], ["/insights", "Insights"],
  ["/simulator", "Simulator"], ["/assistant", "Assistant"], ["/documents", "Documents"], ["/alerts", "Alerts"], ["/settings", "Settings"],
];

function App() {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const alerts = useApi("notifications/", !!user);
  if (!user) return <SignIn />;
  return (
    <div className="shell">
      <aside className={open ? "open" : ""}>
        <div className="brand"><span>Portfolio</span><button className="menu" aria-expanded={open} onClick={() => setOpen(!open)}>Menu</button></div>
        <nav onClick={() => setOpen(false)}>{links.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === "/"}>{label}
            {to === "/alerts" && alerts.data?.unread > 0 && <span className="badge" aria-label={`${alerts.data.unread} unread`}>{alerts.data.unread}</span>}
          </NavLink>))}</nav>
        <footer><span title={user.email}>{user.name || user.email}</span><button className="link" onClick={signOut}>Sign out</button></footer>
      </aside>
      <main key={pathname}>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/investments" element={<Investments />} />
          <Route path="/investments/:id" element={<Investment />} />
          <Route path="/transactions" element={<Transactions />} />
          <Route path="/insights" element={<Insights />} />
          <Route path="/simulator" element={<Simulator />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route path="/documents" element={<Documents />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode><QueryClientProvider client={client}><BrowserRouter><AuthProvider><App /></AuthProvider></BrowserRouter></QueryClientProvider></StrictMode>,
);
