import { useState } from "react";
import { QrCode, Download } from "lucide-react";
import { api } from "./api";
import { Dialog } from "./shared";

export function TicketWallet({ booking }) {
  const [items, setItems] = useState(null);
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const url = "/bookings/" + booking.id + "/tickets";
  const ticket = items?.[index];

  async function load(pdf = false) {
    setBusy(true);
    setError("");
    try {
      if (!pdf) {
        const data = await api(url, "POST");
        setIndex(0);
        setItems(data);
      } else {
        const file = await api(url + "/" + ticket.number + ".pdf");
        const link = document.createElement("a");
        link.href = URL.createObjectURL(file);
        link.download =
          "CheckKaro-" + booking.id + "-" + ticket.number + ".pdf";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button className="secondary" disabled={busy} onClick={() => load()}>
        <QrCode />
        View tickets
      </button>
      {error && !ticket && <p role="alert">{error}</p>}
      {ticket && (
        <Dialog
          title={"Ticket " + ticket.number}
          busy={busy}
          close={() => {
            setItems(null);
            setError("");
          }}
        >
          <div className="stack">
            <h3>{booking.event.name}</h3>
            <p>
              Booking #{booking.id} · {booking.event.event_code}
            </p>
            {ticket.checked_in ? (
              <b>Already checked in</b>
            ) : (
              <>
                <img
                  src={ticket.qr}
                  alt={"Ticket " + ticket.number + " QR code"}
                  style={{ width: 240, maxWidth: "100%", margin: "auto" }}
                />
                <code
                  style={{
                    overflowWrap: "anywhere",
                    textAlign: "center",
                    fontSize: 13,
                  }}
                >
                  {ticket.token}
                </code>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => load(true)}
                >
                  <Download />
                  Download PDF
                </button>
              </>
            )}
            {error && <p role="alert">{error}</p>}
            {items.length > 1 && (
              <div className="line">
                <button
                  className="secondary"
                  disabled={busy || !index}
                  onClick={() => {
                    setIndex(index - 1);
                    setError("");
                  }}
                >
                  Previous
                </button>
                <span>
                  {index + 1} / {items.length}
                </span>
                <button
                  className="secondary"
                  disabled={busy || index === items.length - 1}
                  onClick={() => {
                    setIndex(index + 1);
                    setError("");
                  }}
                >
                  Next ticket
                </button>
              </div>
            )}
          </div>
        </Dialog>
      )}
    </>
  );
}

async function readQR(file) {
  const { default: jsQR } = await import("jsqr");
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  if (file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf")) {
    const { renderTicket } = await import("./ticketPdf");
    await renderTicket(file, canvas);
  } else {
    const image = await createImageBitmap(file);
    try {
      const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
      canvas.width = Math.round(image.width * scale);
      canvas.height = Math.round(image.height * scale);
      ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    } finally {
      image.close();
    }
  }
  const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const result = jsQR(data, canvas.width, canvas.height);
  if (!result)
    throw new Error(
      "No QR code found. Choose a ticket PDF, a clearer image or paste the ticket code.",
    );
  return result.data;
}

export function Gate() {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  function clear() {
    setMessage("");
    setError("");
  }
  async function handle(file) {
    clear();
    setBusy(true);
    try {
      if (file) {
        setToken("");
        setToken(await readQR(file));
      } else {
        const result = await api("/tickets/check-in", "POST", {
          event_code: code.trim(),
          token: token.trim(),
        });
        setToken("");
        setMessage(
          "Admitted · " +
            result.event +
            " · Booking #" +
            result.booking +
            " · Ticket " +
            result.number,
        );
      }
    } catch (err) {
      setError(
        err.status === 404
          ? "Ticket or event code did not match."
          : err.message,
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <button className="secondary" onClick={() => setOpen(true)}>
        <QrCode />
        Scan ticket
      </button>
      {open && (
        <Dialog
          title="Check in a guest"
          busy={busy}
          close={() => {
            clear();
            setOpen(false);
            setToken("");
          }}
        >
          <div className="stack">
            <label>
              Event code
              <input
                value={code}
                disabled={busy}
                placeholder="EVT001"
                onChange={(e) => {
                  clear();
                  setCode(e.target.value);
                }}
              />
            </label>
            <label>
              Ticket PDF or QR image
              <input
                disabled={busy}
                type="file"
                accept="application/pdf,.pdf,image/*"
                onChange={(e) => {
                  const file = e.target.files[0];
                  e.target.value = "";
                  if (file) handle(file);
                }}
              />
            </label>
            <label>
              Ticket code
              <input
                value={token}
                disabled={busy}
                placeholder="Scan or paste the code"
                onChange={(e) => {
                  clear();
                  setToken(e.target.value);
                }}
              />
            </label>
            {message && (
              <b role="status" className="valid">
                {message}
              </b>
            )}
            {error && <p role="alert">{error}</p>}
            <button
              disabled={busy || !code.trim() || !token.trim()}
              className="primary"
              onClick={() => handle(null)}
            >
              Check in
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}
