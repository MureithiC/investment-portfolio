import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import type { Row } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, Field, values } from "../ui";

export default function SignIn() {
  const { enter } = useAuth();
  const [fresh, setFresh] = useState(false);
  const go = useMutation<void, Error, Row>({ mutationFn: (b) => enter(fresh ? "register" : "login", b) });
  return (
    <div className="signin">
      <div>
        <h1>All your investments, in one place.</h1>
        <p className="muted">Track funds, SACCOs, bonds, shares, crypto and property together, whichever institution holds them.</p>
      </div>
      <form className="card" onSubmit={(e) => go.mutate(values(e))} key={String(fresh)}>
        <h2>{fresh ? "Create your account" : "Sign in"}</h2>
        {fresh && <Field label="Name"><input name="name" autoComplete="name" maxLength={120} /></Field>}
        <Field label="Email"><input name="email" type="email" required autoComplete="email" /></Field>
        <Field label="Password" hint={fresh ? "At least 8 characters, and not a common password." : undefined}><input name="password" type="password" required minLength={fresh ? 8 : undefined} autoComplete={fresh ? "new-password" : "current-password"} /></Field>
        <ErrorNote error={go.error} />
        <button className="primary" disabled={go.isPending}>{fresh ? "Create account" : "Sign in"}</button>
        <button type="button" className="link" onClick={() => { setFresh(!fresh); go.reset(); }}>{fresh ? "I already have an account" : "Create an account"}</button>
      </form>
    </div>
  );
}
