import { useEffect, useState } from "react";
import {
  Search,
  SlidersHorizontal,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  Minus,
  Plus,
} from "lucide-react";
import { checkout } from "./checkout";
import { api } from "./api";
import { Meta, Dialog, photo, money, date, started } from "./shared";

function Reserve({ event: e, close, refresh }) {
  const [count, setCount] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [hold, setHold] = useState(null);
  const [paying, setPaying] = useState(false);
  const [proof, setProof] = useState(null);
  const [seconds, setSeconds] = useState(0);
  const base = "/events/" + e.id + "/holds";
  const expired = hold && (seconds === 0 || started(e));

  useEffect(() => {
    if (!hold) return;
    const update = () => {
      const left = Math.ceil((hold.deadline - Date.now()) / 1000);
      setSeconds(Math.max(0, left));
    };
    const id = setInterval(update, 250);
    return () => clearInterval(id);
  }, [hold]);

  async function perform(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      refresh();
    }
  }

  function reserve() {
    perform(async () => {
      const start = Date.now();
      const result = await api(base, "POST", { tickets: count });
      const deadline = start + result.seconds_left * 1000;
      setSeconds(Math.max(0, Math.ceil((deadline - Date.now()) / 1000)));
      setHold({ ...result, deadline });
    });
  }

  function confirm() {
    perform(async () => {
      const path = base + "/" + hold.id;
      let payment = proof;
      if (hold.payment_required && !payment) {
        setPaying(true);
        try {
          payment = await checkout(path, hold, e.name);
        } finally {
          setPaying(false);
        }
        if (!payment) return;
        setProof(payment);
      }
      const booking = payment
        ? await api(path + "/verify", "POST", payment)
        : await api(path + "/confirm", "POST");
      setProof(null);
      setReceipt(booking);
      setHold(null);
    });
  }

  function dismiss() {
    if (!hold || expired || proof) {
      if (hold) refresh();
      close();
      return;
    }
    perform(async () => {
      await api(base + "/" + hold.id + "/release", "POST");
      close();
    });
  }

  // Native modal dialogs sit above Razorpay's iframe. Unmount the dialog
  // during Checkout while retaining the hold and its original deadline.
  if (paying) return <p role="status">Opening Razorpay Test Mode…</p>;
  const total = money((Math.round(Number(e.ticket_price) * 100) * count) / 100);
  const title = receipt
    ? "Booking confirmed"
    : hold
      ? "Review tickets"
      : "Event details";
  return (
    <Dialog title={title} busy={busy} close={dismiss}>
      <div className="stack">
        <img className="cover" src={photo(e)} alt="" />
        <div>
          <small>
            {e.category} · {e.event_code}
          </small>
          <h3>{e.name}</h3>
        </div>
        <Meta event={e} />
        {error && <p role="alert">{error}</p>}
        {receipt ? (
          <>
            <p>
              Booking #{receipt.id} · {receipt.tickets} ticket(s) ·{" "}
              {money(receipt.total_price)}
            </p>
            <button className="primary" onClick={close}>
              Done
            </button>
          </>
        ) : proof ? (
          <>
            <p>
              Payment received. Check verification before attempting another
              payment.
            </p>
            <button className="primary" disabled={busy} onClick={confirm}>
              {busy ? "Verifying…" : "Retry verification"}
            </button>
          </>
        ) : expired && !busy ? (
          <>
            <p role="status">
              Your hold expired. Check availability before trying again.
            </p>
            <button className="primary" onClick={dismiss}>
              Back to events
            </button>
          </>
        ) : hold ? (
          <>
            <div className="line">
              <b>
                {hold.tickets} {hold.tickets === 1 ? "ticket" : "tickets"} ·{" "}
                {money(hold.total_price)}
              </b>
              <b
                role="timer"
                aria-label="Time left"
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {Math.floor(seconds / 60)}:
                {String(seconds % 60).padStart(2, "0")}
              </b>
            </div>
            <p>
              {hold.payment_required
                ? "Razorpay Test Mode · Simulated payment. Finish before your hold expires."
                : "Confirm before the timer runs out. Closing this window releases your seats."}
            </p>
            <button
              className="primary"
              disabled={busy || expired}
              onClick={confirm}
            >
              {hold.payment_required ? "Pay now" : "Confirm booking"} ·{" "}
              {money(hold.total_price)}
            </button>
            <button className="textbtn" disabled={busy} onClick={dismiss}>
              Release seats
            </button>
          </>
        ) : (
          <>
            <div className="line">
              <div>
                <b>{money(e.ticket_price)} per ticket</b>
                <p>{e.seats_available} available</p>
              </div>
              <div className="flex items-center gap-3">
                <button
                  className="icon"
                  aria-label="Remove ticket"
                  onClick={() => setCount(count - 1)}
                  disabled={busy || count <= 1}
                >
                  <Minus />
                </button>
                <b>{count}</b>
                <button
                  className="icon"
                  aria-label="Add ticket"
                  onClick={() => setCount(count + 1)}
                  disabled={busy || count >= e.seats_available}
                >
                  <Plus />
                </button>
              </div>
            </div>
            <p>We’ll hold your seats for up to 5 minutes while you review.</p>
            <button
              disabled={busy || started(e) || count > e.seats_available}
              className="primary"
              onClick={reserve}
            >
              {busy
                ? "Holding…"
                : started(e)
                  ? "Started"
                  : "Hold seats · " + total}
            </button>
          </>
        )}
      </div>
    </Dialog>
  );
}

function Filters({ filters, apply, categories }) {
  const [expanded, setExpanded] = useState(false);
  const [values, setValues] = useState(filters);
  function field(name, label, type = "text") {
    return (
      <label>
        {label}
        <input
          type={type}
          min={type === "number" ? 0 : undefined}
          step={type === "number" ? "0.01" : undefined}
          name={name}
          value={values[name] || ""}
          onChange={(e) => setValues({ ...values, [name]: e.target.value })}
        />
      </label>
    );
  }
  function reset() {
    setValues({});
    apply({});
  }
  const invalid =
    (values.start_date &&
      values.end_date &&
      values.start_date > values.end_date) ||
    (values.min_price &&
      values.max_price &&
      +values.min_price > +values.max_price);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!invalid) apply(values);
      }}
    >
      <div className="searchbar">
        <div className="query">
          <Search />
          <input
            type="search"
            aria-label="Search by event name"
            placeholder="Search events by name"
            value={values.name || ""}
            onChange={(e) => setValues({ ...values, name: e.target.value })}
          />
        </div>
        <button
          type="button"
          className="secondary"
          aria-expanded={expanded}
          onClick={() => setExpanded(!expanded)}
        >
          <SlidersHorizontal />
          Filters
        </button>
        <button className="dark">Search</button>
      </div>
      {expanded && (
        <div className="filters">
          {field("venue", "Venue")}
          {field("start_date", "From", "date")}
          {field("end_date", "To", "date")}
          {field("min_price", "Min ₹", "number")}
          {field("max_price", "Max ₹", "number")}
        </div>
      )}
      {invalid && <p role="alert">Check the start and end of each range.</p>}
      <div className="chips">
        {["", ...categories].map((c) => (
          <button
            type="button"
            key={c}
            className={c === (filters.category || "") ? "selected" : ""}
            onClick={() => {
              if (!invalid) {
                const next = { ...values, category: c };
                setValues(next);
                apply(next);
              }
            }}
          >
            {c || "All events"}
          </button>
        ))}
        <button type="button" className="textbtn" onClick={reset}>
          Reset
        </button>
      </div>
    </form>
  );
}

export default function Discover({
  events: inventory,
  categories,
  apply,
  filters,
  refresh,
  loading,
}) {
  const events = inventory.map((item) => ({
    ...item,
    seats_available: item.bookable_seats ?? item.seats_available,
  }));
  const [chosen, setChosen] = useState(null),
    [index, setIndex] = useState(0);
  const featured = events
    .filter((e) => e.seats_available > 0 && !started(e))
    .slice(0, 5);
  const e = featured[index % featured.length];
  const filtered = Object.values(filters).some(Boolean);
  return (
    <>
      {e && !filtered && (
        <section
          className="hero"
          style={{
            backgroundImage:
              "linear-gradient(90deg,rgba(14,13,23,.94),rgba(14,13,23,.54) 52%,rgba(14,13,23,.09)),url(" +
              photo(e) +
              ")",
          }}
        >
          <small>
            <i /> FEATURED EVENT &nbsp; / &nbsp; {e.category}
          </small>
          <h1>{e.name}</h1>
          <Meta event={e} />
          <div className="line">
            <button className="primary" onClick={() => setChosen(e)}>
              Book tickets <ArrowUpRight />
            </button>
            {featured.length > 1 && (
              <div className="flex items-center gap-2">
                <b>
                  {(index % featured.length) + 1} / {featured.length}
                </b>
                <button
                  className="icon"
                  aria-label="Previous event"
                  onClick={() =>
                    setIndex((index + featured.length - 1) % featured.length)
                  }
                >
                  <ChevronLeft />
                </button>
                <button
                  className="icon"
                  aria-label="Next event"
                  onClick={() => setIndex((index + 1) % featured.length)}
                >
                  <ChevronRight />
                </button>
              </div>
            )}
          </div>
        </section>
      )}
      <h2>{filtered ? "Search results" : "Upcoming events"}</h2>
      <Filters
        filters={filters}
        categories={categories}
        apply={(v) => {
          setIndex(0);
          apply(v);
        }}
      />
      {loading ? (
        <div className="cards">
          {[1, 2, 3].map((n) => (
            <div
              className="animate-pulse h-64 rounded-2xl bg-stone-200"
              key={n}
            />
          ))}
        </div>
      ) : !events.length ? (
        <p className="empty">
          {filtered
            ? "No matches. Try another date or reset the filters."
            : "No upcoming events yet."}
        </p>
      ) : (
        <div className="cards">
          {events.map((item) => (
            <article className="card" key={item.id}>
              <div className="visual">
                <img src={photo(item)} alt="" />
                <div className="stamp">
                  {date(item.date_time, { day: "2-digit" })}
                  <small>{date(item.date_time, { month: "short" })}</small>
                </div>
              </div>
              <div className="info">
                <small>{item.category}</small>
                <h3>{item.name}</h3>
                <Meta event={item} />
                <div className="line">
                  <div>
                    <b>{money(item.ticket_price)}</b>
                    <p>{item.seats_available} seats left</p>
                  </div>
                  <button
                    className="secondary"
                    disabled={started(item) || !item.seats_available}
                    onClick={() => setChosen(item)}
                  >
                    {started(item)
                      ? "Started"
                      : !item.seats_available
                        ? "Sold out"
                        : "Book"}
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
      {chosen && (
        <Reserve
          event={events.find((x) => x.id === chosen.id) || chosen}
          close={() => setChosen(null)}
          refresh={refresh}
        />
      )}
    </>
  );
}
