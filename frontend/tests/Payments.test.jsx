// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  render,
  screen,
  cleanup,
  fireEvent,
  waitFor,
} from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import Discover from "../src/Discover";
import { api } from "../src/api";

vi.mock("../src/api", () => ({ api: vi.fn() }));
const event = {
  id: 7,
  name: "Delhi Live",
  category: "Concert",
  venue: "Delhi",
  seats_available: 2,
  ticket_price: "300.00",
  date_time: "2099-12-10T19:30:00Z",
};
const path = "/events/7/holds";
const callback = {
  razorpay_order_id: "order_demo",
  razorpay_payment_id: "pay_demo",
  razorpay_signature: "sig",
};
let options;
const click = async (name) =>
  fireEvent.click(await screen.findByRole("button", { name }));

beforeEach(async () => {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () {
      this.open = true;
    };
    HTMLDialogElement.prototype.close = function () {
      this.open = false;
    };
  }
  options = undefined;
  vi.stubGlobal(
    "Razorpay",
    class {
      constructor(config) {
        this.config = config;
      }
      open() {
        options = this.config;
      }
    },
  );
  api
    .mockReset()
    .mockResolvedValueOnce({
      id: "abc",
      tickets: 1,
      total_price: "300.00",
      seconds_left: 300,
      payment_required: true,
    })
    .mockResolvedValueOnce({
      key: "rzp_test_example",
      order_id: "order_demo",
      amount: 30000,
      currency: "INR",
    });
  render(
    <Discover
      events={[event]}
      categories={[]}
      filters={{}}
      refresh={() => {}}
    />,
  );
  await click("Book");
  await click(/Hold seats/);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function openCheckout() {
  await click(/Pay now/i);
  await waitFor(() => expect(options).toBeDefined());
  expect(options.order_id).toBe("order_demo");
  expect(options.amount).toBe(30000);
  expect(screen.queryByText("Booking confirmed")).toBeNull();
}

it("confirms tickets only after server verification", async () => {
  await openCheckout();
  api.mockResolvedValueOnce({ id: 9, tickets: 1, total_price: "300.00" });
  options.handler(callback);
  expect(await screen.findByText("Booking confirmed")).toBeVisible();
  expect(api).toHaveBeenLastCalledWith(path + "/abc/verify", "POST", callback);
});

it("dismissal returns to the hold without a booking", async () => {
  await openCheckout();
  options.modal.ondismiss();
  expect(await screen.findByRole("button", { name: /Pay now/i })).toBeEnabled();
  expect(api).toHaveBeenCalledTimes(2);
});

it("retries verification without opening a second payment", async () => {
  await openCheckout();
  api.mockRejectedValueOnce(new Error("Payment pending"));
  options.handler(callback);
  expect(await screen.findByRole("alert")).toHaveTextContent("Payment pending");
  api.mockResolvedValueOnce({ id: 9, tickets: 1, total_price: "300.00" });
  await click(/Retry verification/i);
  expect(await screen.findByText("Booking confirmed")).toBeVisible();
  expect(api.mock.calls.slice(2).map(([url]) => url)).toEqual([
    path + "/abc/verify",
    path + "/abc/verify",
  ]);
});
