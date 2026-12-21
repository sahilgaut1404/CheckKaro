// @vitest-environment jsdom
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import "@testing-library/jest-dom/vitest";
import { TicketWallet, Gate } from "../src/Tickets";
import { api } from "../src/api";

vi.mock("../src/api", () => ({ api: vi.fn() }));
const booking = { id: 7, event: { name: "Delhi Live" } };
const click = async (name) =>
  fireEvent.click(await screen.findByRole("button", { name }));
beforeEach(() => {
  api.mockReset();
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
});
afterEach(cleanup);

it("shows separate tickets and hides downloads for used tickets", async () => {
  api.mockResolvedValueOnce([
    { number: 1, token: "aa", qr: "data:image/png;base64,AA==" },
    { number: 2, checked_in: "done" },
  ]);
  render(<TicketWallet booking={booking} />);
  await click("View tickets");
  await screen.findByRole("dialog", { name: "Ticket 1" });
  expect(await screen.findByAltText("Ticket 1 QR code")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/bookings/7/tickets", "POST");
  await click("Next ticket");
  expect(screen.getByText("Already checked in")).toBeVisible();
  expect(screen.queryByText("Download PDF")).toBeNull();
});

it("requires an event code and explicit admission", async () => {
  api.mockResolvedValueOnce({ number: 2, event: "Delhi Live", booking: 7 });
  render(<Gate />);
  await click("Scan ticket");
  expect(screen.getByText("Check in")).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Event code"), {
    target: { value: "EV1" },
  });
  fireEvent.change(screen.getByLabelText("Ticket code"), {
    target: { value: "abc" },
  });
  expect(api).not.toHaveBeenCalled();
  await click("Check in");
  expect(await screen.findByText(/Admitted/)).toBeVisible();
  expect(api).toHaveBeenCalledWith("/tickets/check-in", "POST", {
    event_code: "EV1",
    token: "abc",
  });
});

it("reports duplicate entry without an admission", async () => {
  api.mockRejectedValueOnce(new Error("Ticket already used."));
  render(<Gate />);
  await click("Scan ticket");
  fireEvent.change(screen.getByLabelText("Event code"), {
    target: { value: "EV1" },
  });
  fireEvent.change(screen.getByLabelText("Ticket code"), {
    target: { value: "abc" },
  });
  await click("Check in");
  expect(await screen.findByRole("alert")).toHaveTextContent("already used");
  expect(screen.queryByText(/Admitted/)).toBeNull();
});
