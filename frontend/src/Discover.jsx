import { useState } from "react";
import {
  Search,
  SlidersHorizontal,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  Minus,
  Plus,
} from "lucide-react";
import { api } from "./api";
import { Meta, Dialog, photo, money, date, started } from "./shared";

function Reserve({ event: e, close, refresh }) {
  const [count, setCount] = useState(1),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [receipt, setReceipt] = useState(null);
  async function book() {
    setBusy(true);
    setError("");
    try {
      setReceipt(
        await api("/events/" + e.id + "/book", "POST", { tickets: count }),
      );
      refresh();
    } catch (err) {
      setError(err.message);
      refresh();
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={receipt ? "Booking confirmed" : "Event details"}
      busy={busy}
      close={close}
    >
      <div className="stack">
        <img className="cover" src={photo(e)} alt="" />
        <div>
          <small>
            {e.category} · {e.event_code}
          </small>
          <h3>{e.name}</h3>
        </div>
        <Meta event={e} />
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
            {error && <p role="alert">{error}</p>}
            <button
              disabled={busy || started(e) || count > e.seats_available}
              className="primary"
              onClick={book}
            >
              {busy
                ? "Booking…"
                : started(e)
                  ? "Started"
                  : "Confirm booking · " +
                    money(
                      (Math.round(Number(e.ticket_price) * 100) * count) / 100,
                    )}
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
  events,
  categories,
  apply,
  filters,
  refresh,
  loading,
}) {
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
