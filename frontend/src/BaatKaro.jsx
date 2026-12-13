import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  CalendarDays,
  MessageCircleMore,
  Ticket,
  Trash2,
  Wallet,
  X,
} from "lucide-react";
import { api } from "./api";
import "./BaatKaro.css";

const suggestions = [
  [CalendarDays, "What's on this weekend?"],
  [Ticket, "Show my bookings"],
  [Wallet, "Find events under ₹1,000"],
];

// Support common Gemini formatting while keeping all output as React text.
function Answer({ text }) {
  return text.split(/\r?\n/).map((raw, i) => {
    const line = raw.replace(/^#{1,6}\s+/, "").replace(/^\s*[-*•]\s+/, "• ");
    return (
      <div key={i}>
        {line
          .split(/(\*\*[^*]+\*\*)/g)
          .map((part, j) =>
            j % 2 ? <strong key={j}>{part.slice(2, -2)}</strong> : part,
          )}
        {!line && <br />}
      </div>
    );
  });
}

export default function BaatKaro({ user }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [history, setHistory] = useState([]);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(null);
  const pending = useRef(null),
    input = useRef(null),
    log = useRef(null),
    launcher = useRef(null);

  useEffect(
    () => () => {
      pending.current?.abort();
      pending.current = null;
    },
    [],
  );
  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);
  useEffect(() => {
    if (open && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [open, history, busy, failed]);

  function close() {
    setOpen(false);
    requestAnimationFrame(() => launcher.current?.focus());
  }

  async function ask(question, retry = false) {
    const message = question.trim();
    if (!message || message.length > 1000 || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setFailed(null);
    if (!retry) {
      setDraft("");
      setHistory((h) => [...h, { from: "me", text: message }]);
    }
    const timer = setTimeout(() => controller.abort(), 65000);
    try {
      const data = await api(
        "/chatbot/ask",
        "POST",
        { message },
        controller.signal,
      );
      if (!data?.answer?.trim()) throw new Error("Empty answer");
      if (pending.current === controller)
        setHistory((h) => [
          ...h,
          { from: "assistant", text: data.answer.trim() },
        ]);
    } catch (err) {
      if (pending.current === controller)
        setFailed({
          message,
          reason:
            err.status === 503
              ? "Baat Karo is temporarily unavailable."
              : controller.signal.aborted
                ? "The request timed out."
                : "Couldn’t get an answer. Check your connection.",
        });
    } finally {
      clearTimeout(timer);
      if (pending.current === controller) {
        pending.current = null;
        setBusy(false);
      }
    }
  }
  if (!open)
    return (
      <button
        ref={launcher}
        className="bk-launch"
        aria-label="Baat Karo"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <MessageCircleMore />
        Baat Karo
      </button>
    );
  return (
    <section
      className="bk-panel"
      role="dialog"
      aria-label="Baat Karo"
      onKeyDown={(e) => {
        if (e.key === "Escape") close();
      }}
    >
      <div className="bk-top">
        <span className="bk-emblem">
          <MessageCircleMore />
        </span>
        <div>
          <strong>Baat Karo</strong>
          <span>CheckKaro event assistant</span>
        </div>
        <button
          aria-label="Clear chat"
          title="Clear chat"
          disabled={busy || !history.length}
          onClick={() => {
            setHistory([]);
            setFailed(null);
            setDraft("");
            input.current?.focus();
          }}
        >
          <Trash2 />
        </button>
        <button aria-label="Close chat" title="Close" onClick={close}>
          <X />
        </button>
      </div>
      <div className="bk-log" ref={log} role="log" aria-live="polite">
        {!history.length ? (
          <div className="bk-start">
            <h2>Hi, {user}!</h2>
            <p>
              Ask me about upcoming shows, available seats or your bookings.
            </p>
            <div className="bk-suggestions">
              {suggestions.map(([Icon, label]) => (
                <button key={label} onClick={() => ask(label)}>
                  <Icon />
                  {label}
                  <ArrowUpRight />
                </button>
              ))}
            </div>
          </div>
        ) : (
          history.map((item, i) => (
            <div key={i} className={"bk-bubble bk-" + item.from}>
              {item.from === "me" ? item.text : <Answer text={item.text} />}
            </div>
          ))
        )}
        {busy && (
          <div
            className="bk-bubble bk-assistant bk-dots"
            aria-label="Getting an answer"
          >
            <i />
            <i />
            <i />
          </div>
        )}
        {failed && (
          <div role="alert" className="bk-error">
            {failed.reason}
            <button type="button" onClick={() => ask(failed.message, true)}>
              Try again
            </button>
          </div>
        )}
      </div>
      <div className="bk-bottom">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(draft);
          }}
        >
          <textarea
            ref={input}
            aria-label="Ask Baat Karo"
            placeholder="Ask about a show or booking…"
            rows={2}
            maxLength={1000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                ask(draft);
              }
            }}
          />
          <button
            type="submit"
            aria-label="Send message"
            disabled={!draft.trim() || busy}
          >
            <ArrowUp />
          </button>
        </form>
        <p>
          Gemini receives your question and relevant results. Keep passwords and
          payment details private.
        </p>
      </div>
    </section>
  );
}
