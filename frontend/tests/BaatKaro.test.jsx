// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import "@testing-library/jest-dom/vitest";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";

let user, requests, reply;
const button = (name) => screen.getByRole("button", { name });
const field = () => screen.getByLabelText("Ask Baat Karo");
const click = (name) => user.click(button(name));
function show() {
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
}
async function open() {
  show();
  await click("Baat Karo");
}
beforeEach(() => {
  user = userEvent.setup();
  sessionStorage.setItem("ck-name", "Sahil");
  sessionStorage.setItem("ck-access", "sample-token");
  requests = [];
  reply = () => ({ answer: "**Delhi Live**\n* Price: ₹800" });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url, options) => {
      let data = [],
        status = 200;
      if (url.endsWith("/events/0/add-seats")) status = 403;
      if (url.endsWith("/chatbot/ask")) {
        requests.push(options);
        data = await reply();
        if (data.detail) status = 503;
      }
      return { ok: status === 200, status, json: async () => data };
    }),
  );
});
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});
it("keeps the assistant off the sign-in screen", () => {
  sessionStorage.clear();
  show();
  expect(screen.queryByRole("button", { name: "Baat Karo" })).toBeNull();
});
it("greets the signed-in user and blocks blank questions", async () => {
  await open();
  expect(screen.getByText(/Hi, Sahil/)).toBeVisible();
  await user.type(field(), "   {Enter}");
  expect(button("Send message")).toBeDisabled();
  expect(requests).toHaveLength(0);
});
it("posts the user's question with the existing access token", async () => {
  await open();
  await user.type(field(), "Delhi mein concert hai?{Enter}");
  expect(await screen.findByText("Delhi Live")).toBeVisible();
  expect(requests[0].method).toBe("POST");
  expect(requests[0].headers.Authorization).toBe("Bearer sample-token");
  expect(JSON.parse(requests[0].body)).toEqual({
    message: "Delhi mein concert hai?",
  });
});
it("preserves answers while closed and clears them on request", async () => {
  await open();
  await click("Show my bookings");
  await screen.findByText("Delhi Live");
  await click("Close chat");
  await click("Baat Karo");
  expect(screen.getByText("Delhi Live")).toBeVisible();
  await click("Clear chat");
  expect(screen.queryByText("Delhi Live")).toBeNull();
});
it("lets the user retry a failed question", async () => {
  reply = () => ({ detail: "Temporarily unavailable" });
  await open();
  await click("Show my bookings");
  await screen.findByRole("alert");
  reply = () => ({ answer: "Two tickets" });
  await click("Try again");
  expect(await screen.findByText("Two tickets")).toBeVisible();
  expect(requests[1].body).toBe(requests[0].body);
});
it("prevents duplicate submissions and aborts pending work on logout", async () => {
  reply = () => new Promise(() => {});
  await open();
  await click("Show my bookings");
  await waitFor(() => expect(requests).toHaveLength(1));
  expect(button("Send message")).toBeDisabled();
  await click("Sign out");
  expect(requests[0].signal.aborted).toBe(true);
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("renders untrusted markup as plain text", async () => {
  reply = () => ({ answer: '<img src=x onerror="alert(1)">' });
  await open();
  await click("Show my bookings");
  expect(await screen.findByText(/<img src=x/)).toBeVisible();
  expect(screen.getByRole("dialog").querySelector("img")).toBeNull();
});
