// @vitest-environment jsdom
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import {
  render,
  screen,
  within,
  cleanup,
  fireEvent,
  waitFor,
} from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";
import { api } from "../src/api";

const event = {
  id: 7,
  event_code: "EV07",
  name: "Delhi Live",
  category: "Concert",
  venue: "Central Park",
  date_time: "2099-12-10T19:30:00+05:30",
  seats_available: 2,
  ticket_price: "999.00",
};
const booking = {
  id: 9,
  event,
  tickets: 2,
  remaining_tickets: 2,
  total_price: "1998.00",
  status: "confirmed",
};
const past = "2020-01-01T10:00:00Z";
const requests = [];
let routes, user;
const button = (name) => screen.findByRole("button", { name });
const click = async (name) => user.click(await button(name));
const change = (label, value) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const request = (key) => requests.find((r) => r.key === key);
const reply = (body, status = 200) => ({ body, status });

beforeEach(() => {
  user = userEvent.setup();
  requests.length = 0;
  routes = {
    "POST /auth/register": reply({ id: 1 }, 201),
    "POST /auth/login": reply({
      access: "access-token",
      refresh: "refresh-token",
    }),
    "OPTIONS /events/0/add-seats": reply({}, 403),
    "GET /events": reply([event]),
    "GET /events/search": reply([event]),
    "GET /bookings/me": reply([booking]),
    "POST /events/7/holds": reply(
      { id: "abc", tickets: 2, total_price: "1998.00", seconds_left: 300 },
      201,
    ),
    "POST /events/7/holds/abc/confirm": reply(booking, 201),
    "POST /events/7/holds/abc/release": reply(null, 204),
    "POST /bookings/9/cancel": reply({
      ...booking,
      remaining_tickets: 0,
      status: "cancelled",
    }),
    "POST /events": reply(event, 201),
    "PUT /events/7": reply(event),
    "DELETE /events/7": reply(null, 204),
    "POST /events/7/add-seats": reply({ ...event, seats_available: 52 }),
  };
  // Keep the real API client and replace only the network boundary.
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url, options) => {
      const { pathname, searchParams } = new URL(url, "http://localhost");
      const key = options.method + " " + pathname.replace(/^.*\/api\//, "/");
      const payload = {
        key,
        query: Object.fromEntries(searchParams),
        body: options.body ? JSON.parse(options.body) : null,
        auth: options.headers.Authorization,
      };
      requests.push(payload);
      const route = routes[key];
      if (!route) throw new Error("Unexpected request " + key);
      const { body, status } =
        typeof route === "function" ? route(payload) : route;
      return {
        ok: status >= 200 && status < 300,
        status,
        json: async () => body,
      };
    }),
  );
  // Older jsdom versions do not implement native modal methods.
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () {
      this.open = true;
    };
    HTMLDialogElement.prototype.close = function () {
      this.open = false;
    };
  }
});
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

function session() {
  sessionStorage.setItem("ck-name", "Sahil");
  sessionStorage.setItem("ck-access", "access-token");
  sessionStorage.setItem("ck-refresh", "refresh-token");
}
function show(path = "/", signedIn = true) {
  if (signedIn) session();
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}
async function manage() {
  routes["OPTIONS /events/0/add-seats"] = reply({});
  show("/admin");
  await button("Add event");
}
function credentials() {
  change("Username", "Sahil");
  change("Password", "Example123!");
}

it("registers a new user before signing in", async () => {
  show("/", false);
  await click("Create account");
  credentials();
  change("Email", "sahil@example.com");
  await click("Create account");
  await button("Book");
  expect(requests.slice(0, 2).map((r) => r.key)).toEqual([
    "POST /auth/register",
    "POST /auth/login",
  ]);
  expect(request("POST /auth/register").body.email).toBe("sahil@example.com");
});
it("signs in and sends the access token to protected endpoints", async () => {
  show("/", false);
  credentials();
  await click("Sign in");
  await button("Book");
  expect(request("GET /events").auth).toBe("Bearer access-token");
});
it("shows a failed login without opening the dashboard", async () => {
  routes["POST /auth/login"] = reply({ detail: "Invalid credentials" }, 401);
  show("/", false);
  credentials();
  await click("Sign in");
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Invalid credentials",
  );
  expect(request("GET /events")).toBeUndefined();
});
it("clears both tokens on sign out", async () => {
  show();
  await button("Book");
  await click("Sign out");
  expect(await button("Sign in")).toBeEnabled();
  expect(sessionStorage.getItem("ck-access")).toBeNull();
  expect(sessionStorage.getItem("ck-refresh")).toBeNull();
});
it("refreshes an expired token and retries the request", async () => {
  session();
  routes["GET /events"] = (r) =>
    r.auth === "Bearer fresh" ? reply([event]) : reply({}, 401);
  routes["POST /auth/refresh"] = reply({ access: "fresh" });
  expect(await api("/events")).toEqual([event]);
  expect(request("POST /auth/refresh").body).toEqual({
    refresh: "refresh-token",
  });
});
it("renders upcoming events without admin controls for regular users", async () => {
  show();
  await button("Book");
  expect(
    screen.getByRole("heading", { level: 3, name: event.name }),
  ).toBeVisible();
  expect(screen.queryByText("Manage events")).not.toBeInTheDocument();
});
it("combines all five filters in a single search", async () => {
  show();
  await button("Book");
  await click("Filters");
  change("Search by event name", "Delhi");
  change("Venue", "Park");
  change("From", "2099-12-01");
  change("To", "2099-12-31");
  change("Min ₹", "500");
  change("Max ₹", "1000");
  await click("Concert");
  await waitFor(() =>
    expect(request("GET /events/search")?.query).toEqual({
      name: "Delhi",
      venue: "Park",
      category: "Concert",
      start_date: "2099-12-01",
      end_date: "2099-12-31",
      min_price: "500",
      max_price: "1000",
    }),
  );
});
it("shows an empty result and restores the list on reset", async () => {
  routes["GET /events/search"] = reply([]);
  show();
  await button("Book");
  change("Search by event name", "Absent");
  await click("Search");
  expect(await screen.findByText(/No matches/)).toBeVisible();
  await click("Reset");
  expect(await button("Book")).toBeEnabled();
});
it("rejects reversed price ranges before sending a request", async () => {
  show();
  await button("Book");
  await click("Filters");
  change("Min ₹", "500");
  change("Max ₹", "100");
  await click("Search");
  expect(screen.getByRole("alert")).toBeVisible();
  expect(request("GET /events/search")).toBeUndefined();
});
it.each([
  ["Sold out", { seats_available: 0 }],
  ["Started", { date_time: past }],
])("disables booking for %s events", async (label, changes) => {
  routes["GET /events"] = reply([{ ...event, ...changes }]);
  show();
  expect(await button(label)).toBeDisabled();
  expect(
    screen.queryByRole("button", { name: "Book tickets" }),
  ).not.toBeInTheDocument();
});
it("limits ticket selection to available seats and submits the total quantity", async () => {
  show();
  await click("Book");
  expect(await button("Remove ticket")).toBeDisabled();
  await click("Add ticket");
  expect(await button("Add ticket")).toBeDisabled();
  await click(/Hold seats.*1,998/);
  expect(await screen.findByRole("timer")).toHaveTextContent(/^(5:00|4:59)/);
  expect(request("POST /events/7/holds/abc/confirm")).toBeUndefined();
  await click(/Confirm booking.*1,998/);
  expect(await screen.findByText("Booking confirmed")).toBeVisible();
  expect(request("POST /events/7/holds").body).toEqual({ tickets: 2 });
});
it("displays booking errors without issuing a confirmation", async () => {
  routes["POST /events/7/holds"] = reply(
    { detail: "This event is sold out." },
    400,
  );
  show();
  await click("Book");
  await click(/Hold seats/);
  expect(await screen.findByRole("alert")).toHaveTextContent("sold out");
  expect(screen.queryByText("Booking confirmed")).toBeNull();
});
it("shows personal bookings and requires confirmation before cancelling", async () => {
  show("/bookings");
  await click("Cancel booking");
  expect(request("POST /bookings/9/cancel")).toBeUndefined();
  routes["GET /bookings/me"] = reply([
    { ...booking, remaining_tickets: 0, status: "cancelled" },
  ]);
  change("Tickets to cancel", "2");
  await click("Confirm cancellation");
  expect(await screen.findByText(/cancelled · #9/i)).toBeVisible();
  expect(request("POST /bookings/9/cancel").body.tickets).toBe(2);
  expect(screen.queryByText("Cancel booking")).toBeNull();
});
it("hides cancellation for a past event", async () => {
  routes["GET /bookings/me"] = reply([
    { ...booking, event: { ...event, date_time: past } },
  ]);
  show("/bookings");
  await screen.findByText(event.name);
  expect(screen.queryByText("Cancel booking")).toBeNull();
});
it("creates an event with an IST start time", async () => {
  await manage();
  await click("Add event");
  change("Event name", "New Show");
  change("Event code", "NEW01");
  change("Category", "Theatre");
  change("Venue", "Delhi");
  change("Date and time (IST)", "2099-12-10T19:30");
  change("Price (₹)", "500");
  change("Available seats", "30");
  await click("Create event");
  expect(request("POST /events").body).toMatchObject({
    event_code: "NEW01",
    date_time: "2099-12-10T19:30:00+05:30",
    seats_available: 30,
  });
});
it("submits edits for the selected event", async () => {
  await manage();
  await click("Edit Delhi Live");
  change("Venue", "New Hall");
  await click("Save changes");
  expect(request("PUT /events/7").body.venue).toBe("New Hall");
});
it("adds seats using a numeric quantity", async () => {
  await manage();
  await click("Add seats");
  change("Additional seats", "50");
  await user.click(
    within(screen.getByRole("dialog")).getByRole("button", {
      name: "Add seats",
    }),
  );
  expect(request("POST /events/7/add-seats").body).toEqual({ seats: 50 });
});
it("only deletes an event after confirmation", async () => {
  await manage();
  await click("Delete Delhi Live");
  expect(request("DELETE /events/7")).toBeUndefined();
  await click("Delete event");
  expect(request("DELETE /events/7")).toBeDefined();
});

it("releases only one selected ticket and keeps the rest confirmed", async () => {
  show("/bookings");
  await click("Cancel booking");
  expect(screen.getByLabelText("Tickets to cancel")).toHaveValue(1);
  const partial = {
    ...booking,
    remaining_tickets: 1,
    remaining_total: "999.00",
  };
  routes["POST /bookings/9/cancel"] = reply(partial);
  routes["GET /bookings/me"] = reply([partial]);
  await click("Confirm cancellation");
  expect(request("POST /bookings/9/cancel").body).toEqual({
    tickets: 1,
    expected_remaining: 2,
  });
  expect(await screen.findByText(/1 active · 1 cancelled/)).toBeVisible();
  await click("Cancel booking");
  expect(screen.getByLabelText("Tickets to cancel")).toHaveAttribute(
    "max",
    "1",
  );
});
it("blocks invalid quantities before calling the cancellation API", async () => {
  show("/bookings");
  await click("Cancel booking");
  for (const value of ["0", "3", "1.5", ""]) {
    change("Tickets to cancel", value);
    expect(await button("Confirm cancellation")).toBeDisabled();
  }
  expect(request("POST /bookings/9/cancel")).toBeUndefined();
});

it("releases a hold when the dialog closes", async () => {
  show();
  await click("Book");
  await click(/Hold seats/);
  await click("Close");
  await waitFor(() =>
    expect(request("POST /events/7/holds/abc/release")).toBeDefined(),
  );
  expect(request("POST /events/7/holds/abc/confirm")).toBeUndefined();
});
it("blocks confirmation after expiry", async () => {
  routes["POST /events/7/holds"] = reply(
    { id: "abc", tickets: 1, total_price: "999", seconds_left: 1 },
    201,
  );
  show();
  await click("Book");
  await click(/Hold seats/);
  expect(
    await screen.findByText(/hold expired/i, {}, { timeout: 3000 }),
  ).toBeVisible();
  expect(screen.queryByRole("button", { name: /Confirm booking/ })).toBeNull();
  expect(request("POST /events/7/holds/abc/confirm")).toBeUndefined();
});
it("uses the available quantity after holds", async () => {
  routes["GET /events"] = reply([{ ...event, bookable_seats: 0 }]);
  show();
  expect(await button("Sold out")).toBeDisabled();
});
