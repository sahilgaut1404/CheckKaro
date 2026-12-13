import { useEffect, useRef, useState } from "react";
import { TicketCheck, X, ArrowRight, MapPin, CalendarDays } from "lucide-react";
import { login } from "./api";

export function Logo() {
  return (
    <span className="logo">
      <TicketCheck size={33} strokeWidth={2.4} />
      Check<span>Karo</span>
    </span>
  );
}
export function photo(e) {
  const key = e.category + " " + e.name;
  const item = [
    [/cricket/i, "cricket"],
    [/sport|run|marathon/i, "sport"],
    [/comedy|stand.up/i, "comedy"],
    [/theat|drama|play/i, "theatre"],
    [/conference|tech|workshop/i, "conference"],
    [/food|dining/i, "food"],
    [/festival/i, "festival"],
    [/concert|music|live/i, "music"],
  ];
  return (
    "/photos/" + (item.find(([re]) => re.test(key))?.[1] || "art") + ".jpg"
  );
}
export const money = (n) =>
  Number(n) === 0
    ? "Free"
    : "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 });
export const started = (e) => Date.parse(e.date_time) <= Date.now();
export const localIST = (value) =>
  new Date(Date.parse(value) + 19800000).toISOString().slice(0, 16);
export const date = (
  v,
  options = {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  },
) =>
  new Date(v).toLocaleString("en-IN", { ...options, timeZone: "Asia/Kolkata" });
export function Meta({ event: e }) {
  return (
    <div className="meta">
      <span>
        <CalendarDays />
        {date(e.date_time)} IST
      </span>
      <span>
        <MapPin />
        {e.venue}
      </span>
    </div>
  );
}
export function Dialog({ title, close, busy, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <div className="line">
        <h2>{title}</h2>
        <button
          className="icon"
          disabled={busy}
          aria-label="Close"
          onClick={close}
        >
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function Auth({ onLogin }) {
  const [signup, setSignup] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onLogin(await login(Object.fromEntries(new FormData(e.currentTarget))));
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }
  return (
    <main className="auth">
      <section>
        <Logo />
        <div>
          <small>CHECKKARO &nbsp; / &nbsp; LIVE EVENTS</small>
          <h1>
            Make plans.
            <br />
            Be there.
          </h1>
          <p>Concerts, match days and a little bit of everything in between.</p>
        </div>
      </section>
      <div className="entry">
        <form className="stack" onSubmit={submit}>
          <div className="mobilelogo">
            <Logo />
          </div>
          <h2>{signup ? "Create an account" : "Welcome back"}</h2>
          <p>
            {signup
              ? "Join CheckKaro to start booking events."
              : "Sign in to explore events and manage your tickets."}
          </p>
          <label>
            Username
            <input
              required
              autoComplete="username"
              name="username"
              placeholder="Your username"
            />
          </label>
          {signup && (
            <label>
              Email
              <input
                type="email"
                name="email"
                required
                autoComplete="email"
                placeholder="you@example.com"
              />
            </label>
          )}
          <label>
            Password
            <input
              type="password"
              name="password"
              required
              minLength={signup ? 8 : 1}
              autoComplete={signup ? "new-password" : "current-password"}
              placeholder={signup ? "At least 8 characters" : "Your password"}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}{" "}
            <ArrowRight />
          </button>
          <p className="text-center">
            {signup ? "Already registered?" : "New to CheckKaro?"}{" "}
            <button
              type="button"
              className="textbtn"
              disabled={busy}
              onClick={() => {
                setSignup(!signup);
                setError("");
              }}
            >
              {signup ? "Sign in" : "Create account"}
            </button>
          </p>
        </form>
      </div>
    </main>
  );
}
