import { TicketWallet } from "./Tickets";
import { useEffect, useState } from "react";
import BaatKaro from "./BaatKaro";
import {
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { LogOut } from "lucide-react";
import { api, canManage, currentUser, signOut } from "./api";
import { Auth, Logo, Dialog, started, photo, money, Meta } from "./shared";
import Discover from "./Discover";
import Manage from "./Manage";

function History({ items, refresh }) {
  const [choice, choose] = useState(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [count, setCount] = useState(1);
  const quantity = Number(count);
  const valid =
    Number.isInteger(quantity) &&
    quantity >= 1 &&
    quantity <= choice?.remaining_tickets;
  async function cancel() {
    if (!valid || busy) return;
    setBusy(true);
    try {
      const updated = await api("/bookings/" + choice.id + "/cancel", "POST", {
        tickets: quantity,
        expected_remaining: choice.remaining_tickets,
      });
      choose(null);
      refresh(
        updated.remaining_tickets > 0
          ? quantity +
              " cancelled. " +
              updated.remaining_tickets +
              " still active."
          : "Booking cancelled.",
      );
    } catch (e) {
      setError(e.message);
      refresh();
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <h2>My bookings</h2>
      {!items.length && (
        <p className="empty">
          Your tickets will appear here after you book an event.
        </p>
      )}
      {items.map((b) => (
        <article key={b.id} className="row">
          <img src={photo(b.event)} alt="" />
          <div className="flex-1">
            <small className={b.status === "confirmed" ? "valid" : ""}>
              {b.status} · #{b.id}
            </small>
            <h3>{b.event.name}</h3>
            <Meta event={b.event} />
          </div>
          <div className="stack">
            <div>
              {b.remaining_tickets === undefined ? (
                <p role="alert">Update the booking API to manage tickets.</p>
              ) : (
                <>
                  <b>
                    {b.remaining_tickets} active ·{" "}
                    {b.tickets - b.remaining_tickets} cancelled
                  </b>
                  {b.remaining_tickets > 0 && (
                    <p>
                      Active value: {money(b.remaining_total ?? b.total_price)}
                    </p>
                  )}
                  <p>
                    Originally {b.tickets} ticket{b.tickets === 1 ? "" : "s"} ·{" "}
                    {money(b.total_price)}
                  </p>
                </>
              )}
            </div>
            {b.status === "confirmed" && b.remaining_tickets > 0 && (<TicketWallet booking={b} />)}
            {b.status === "confirmed" &&
              b.remaining_tickets > 0 &&
              !started(b.event) && (
                <button
                  className="secondary danger"
                  onClick={() => {
                    setCount(1);
                    choose(b);
                    setError("");
                  }}
                >
                  Cancel booking
                </button>
              )}
          </div>
        </article>
      ))}
      {choice && (
        <Dialog title="Cancel tickets" busy={busy} close={() => choose(null)}>
          <div className="stack">
            <div>
              <h3>{choice.event.name}</h3>
              <p>
                Booking #{choice.id} · {choice.remaining_tickets} active
              </p>
            </div>
            <label>
              Tickets to cancel
              <input
                type="number"
                min="1"
                max={choice.remaining_tickets}
                step="1"
                required
                value={count}
                disabled={busy}
                onChange={(e) => {
                  setCount(e.target.value);
                  setError("");
                }}
              />
            </label>
            {valid ? (
              <div className="rounded-xl bg-stone-100 p-4">
                <b>
                  {quantity === choice.remaining_tickets
                    ? "This cancels the entire remaining booking."
                    : choice.remaining_tickets -
                      quantity +
                      " ticket(s) will stay confirmed."}
                </b>
                <p>Unused tickets with the highest numbers are cancelled first.</p>
                <p>Seats released: {quantity}</p>
                <p>
                  Value of tickets kept:{" "}
                  {quantity === choice.remaining_tickets
                    ? "₹0"
                    : money(
                        (Math.round(
                          (Number(choice.total_price) * 100) / choice.tickets,
                        ) *
                          (choice.remaining_tickets - quantity)) /
                          100,
                      )}
                </p>
              </div>
            ) : (
              <p role="alert">
                Enter a whole number from 1 to {choice.remaining_tickets}.
              </p>
            )}
            {error && <p role="alert">{error}</p>}
            <button
              className="primary"
              disabled={busy || !valid || started(choice.event)}
              onClick={cancel}
            >
              Confirm cancellation
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}

function Dashboard({ user }) {
  const path = useLocation().pathname;
  const [admin, setAdmin] = useState(null),
    [list, setList] = useState([]),
    [results, setResults] = useState([]),
    [history, setHistory] = useState([]);
  const [filters, setFilters] = useState({}),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [version, reload] = useState(0);
  const [, tick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => tick((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, []);
  useEffect(() => {
    if (!notice) return;
    const id = setTimeout(() => setNotice(""), 3200);
    return () => clearTimeout(id);
  }, [notice]);
  function refresh(message) {
    setNotice(message || "");
    reload((v) => v + 1);
  }
  useEffect(() => {
    const controller = new AbortController();
    const get = (url) => api(url, "GET", undefined, controller.signal);
    async function load() {
      setError("");
      setLoading(true);
      try {
        if (admin === null) {
          const role = await canManage();
          if (controller.signal.aborted) return;
          setAdmin(role);
          return;
        }
        if (path === "/bookings") {
          setHistory(await get("/bookings/me"));
        } else {
          const query = new URLSearchParams(
            Object.entries(filters).filter(([, v]) => v),
          );
          const filtering = path === "/" && query.size;
          const all = await get("/events");
          const matching = filtering
            ? await get("/events/search?" + query)
            : all;
          if (!controller.signal.aborted) {
            setList(all);
            setResults(matching);
          }
        }
      } catch (e) {
        if (!controller.signal.aborted) setError(e.message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    load();
    return () => controller.abort();
  }, [path, filters, version, admin]);
  const props = { refresh, loading };
  return (
    <>
      <header>
        <div className="wrap bar">
          <NavLink to="/">
            <Logo />
          </NavLink>
          <nav>
            <NavLink to="/">Discover</NavLink>
            <NavLink to="/bookings">My bookings</NavLink>
            {admin && <NavLink to="/admin">Manage events</NavLink>}
          </nav>
          <div className="profile">
            <b>{user.slice(0, 1).toUpperCase()}</b>
            <span>{user}</span>
            <button
              className="icon"
              onClick={signOut}
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap content">
        {notice && <div role="status">{notice}</div>}
        {error && (
          <p role="alert">
            {error}{" "}
            <button className="textbtn" onClick={() => refresh()}>
              Retry
            </button>
          </p>
        )}
        <Routes>
          <Route
            path="/"
            element={
              <Discover
                {...props}
                filters={filters}
                apply={setFilters}
                categories={[...new Set(list.map((x) => x.category))]}
                events={results}
              />
            }
          />
          <Route
            path="/bookings"
            element={
              loading ? (
                <p>Loading tickets…</p>
              ) : (
                <History items={history} {...props} />
              )
            }
          />
          <Route
            path="/admin"
            element={
              admin === false ? (
                <Navigate replace to="/" />
              ) : loading || admin === null ? (
                <p>Loading events…</p>
              ) : (
                <Manage {...props} events={list} />
              )
            }
          />
          <Route path="*" element={<Navigate replace to="/" />} />
        </Routes>
      </main>

      <BaatKaro key={user} user={user} />
    </>
  );
}

export default function App() {
  const navigate = useNavigate();
  const [user, setUser] = useState(currentUser);
  useEffect(() => {
    function logout() {
      setUser(null);
      navigate("/", { replace: true });
    }
    window.addEventListener("ck-logout", logout);
    return () => window.removeEventListener("ck-logout", logout);
  }, [navigate]);
  return user ? <Dashboard user={user} /> : <Auth onLogin={setUser} />;
}
