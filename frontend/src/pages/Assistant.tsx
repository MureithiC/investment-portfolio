import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Row } from "../api";
import { Card, Empty, ErrorNote, Load, Page, useApi } from "../ui";

const IDEAS = ["Which of my investments has done best this year, and why?", "Where am I most concentrated?", "Which values are out of date?"];

export default function Assistant() {
  const status = useApi("intelligence/assistant/");
  const [chat, setChat] = useState<Row[]>([]), [text, setText] = useState("");
  const ask = useMutation<Row, Error, string>({
    mutationFn: (q) => api("intelligence/assistant/", "POST", { messages: [...chat, { role: "user", content: q }].slice(-29) }),
    onSuccess: (r, q) => { setChat((c) => [...c, { role: "user", content: q }, { role: "assistant", content: r.reply }]); setText(""); },
  });
  return (
    <Page title="Assistant" actions={chat.length > 0 && <button onClick={() => setChat([])}>New chat</button>}>
      <Load q={status}>{(s: Row) => !s.enabled
        ? <Card><Empty title="The assistant is not set up">Add an Anthropic API key as ANTHROPIC_API_KEY in the .env file, then restart the API.</Empty></Card>
        : <Card>
          <div className="chat" aria-live="polite">
            {!chat.length && !ask.isPending && <div className="choices">{IDEAS.map((i) => <button key={i} onClick={() => ask.mutate(i)}>{i}</button>)}</div>}
            {chat.map((m, i) => <p key={i} className={m.role}>{m.content}</p>)}
            {ask.isPending && <><p className="user">{ask.variables}</p><p className="assistant muted">Looking through your records…</p></>}
          </div>
          <ErrorNote error={ask.error} />
          <form className="ask" onSubmit={(e) => { e.preventDefault(); if (text.trim()) ask.mutate(text.trim()); }}>
            <input aria-label="Your question" placeholder="Ask about your investments" maxLength={8000} value={text} onChange={(e) => setText(e.target.value)} />
            <button className="primary" disabled={ask.isPending || !text.trim()}>Ask</button>
          </form>
        </Card>}</Load>
      <p className="muted small">Each question sends your investment records to Anthropic to be answered. Replies can be wrong and are not financial advice.</p>
    </Page>
  );
}
