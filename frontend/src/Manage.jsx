import { Gate } from "./Tickets";
import { useState } from "react";
import { Pencil, Plus, Trash2, Armchair } from "lucide-react";
import { api } from "./api";
import { date, localIST, photo, money, Dialog } from "./shared";

export default function Manage({ events, refresh }) {
  const [action, setAction] = useState(null);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  function open(type, event) {
    setError("");
    setAction({ type, event });
  }
  const current = action?.event;
  async function submit(e) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.currentTarget));
    const path = "/events" + (current ? "/" + current.id : "");
    setBusy(true);
    setError("");
    try {
      if (action.type === "Delete event") await api(path, "DELETE");
      else if (action.type === "Add seats")
        await api(path + "/add-seats", "POST", { seats: Number(body.seats) });
      else {
        body.seats_available = Number(body.seats_available);
        body.date_time += ":00+05:30";
        await api(path, current ? "PUT" : "POST", body);
      }
      setAction(null);
      refresh("Event list updated.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="line">
        <h2>Manage events</h2>
        <button className="primary" onClick={() => open("Create event")}>
          <Plus />
          Add event
        </button>
      </div>
      <Gate />
      {!events.length && (
        <p className="empty">Add your first upcoming event.</p>
      )}
      {events.map((e) => (
        <article key={e.id} className="row">
          <img src={photo(e)} alt="" />
          <div className="flex-1">
            <small>
              {e.event_code} · {e.category}
            </small>
            <h3>{e.name}</h3>
            <p>
              {date(e.date_time)} IST · {e.venue}
            </p>
            <p>
              {money(e.ticket_price)} · {e.bookable_seats ?? e.seats_available} seats available
            </p>
          </div>
          <div className="flex gap-2">
            <button className="secondary" onClick={() => open("Add seats", e)}>
              <Armchair />
              Add seats
            </button>
            <button
              className="icon"
              aria-label={"Edit " + e.name}
              onClick={() => open("Edit event", e)}
            >
              <Pencil />
            </button>
            <button
              className="icon danger"
              aria-label={"Delete " + e.name}
              onClick={() => open("Delete event", e)}
            >
              <Trash2 />
            </button>
          </div>
        </article>
      ))}
      {action && (
        <Dialog busy={busy} title={action.type} close={() => setAction(null)}>
          <form className="stack" key={action.type} onSubmit={submit}>
            {action.type === "Delete event" ? (
              <p>
                Delete <b>{current.name}</b>? This also permanently removes its
                bookings.
              </p>
            ) : action.type === "Add seats" ? (
              <>
                <p>
                  {current.name} · {current.bookable_seats ?? current.seats_available} seats available
                </p>
                <label>
                  Additional seats
                  <input type="number" min="1" required name="seats" />
                </label>
              </>
            ) : (
              <>
                <label>
                  Event name
                  <input
                    name="name"
                    required
                    maxLength="200"
                    defaultValue={current?.name}
                  />
                </label>
                <div className="pair">
                  <label>
                    Event code
                    <input
                      required
                      name="event_code"
                      maxLength="30"
                      defaultValue={current?.event_code}
                    />
                  </label>
                  <label>
                    Category
                    <input
                      required
                      name="category"
                      list="categories"
                      maxLength="100"
                      defaultValue={current?.category}
                    />
                  </label>
                </div>
                <datalist id="categories">
                  {[
                    "Concert",
                    "Conference",
                    "Sports",
                    "Theatre",
                    "Comedy",
                    "Food",
                    "Workshop",
                  ].map((c) => (
                    <option value={c} key={c} />
                  ))}
                </datalist>
                <label>
                  Venue
                  <input
                    name="venue"
                    required
                    maxLength="250"
                    defaultValue={current?.venue}
                  />
                </label>
                <label>
                  Date and time (IST)
                  <input
                    required
                    type="datetime-local"
                    name="date_time"
                    defaultValue={current ? localIST(current.date_time) : ""}
                  />
                </label>
                <div className="pair">
                  <label>
                    Price (₹)
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      name="ticket_price"
                      defaultValue={current?.ticket_price}
                    />
                  </label>
                  <label>
                    Available seats
                    <input
                      required
                      type="number"
                      min="0"
                      name="seats_available"
                      defaultValue={current?.seats_available}
                    />
                  </label>
                </div>
              </>
            )}
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={busy}>
              {busy
                ? "Saving…"
                : action.type === "Edit event"
                  ? "Save changes"
                  : action.type}
            </button>
          </form>
        </Dialog>
      )}
    </>
  );
}
