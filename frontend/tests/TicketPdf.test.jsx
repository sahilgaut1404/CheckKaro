// @vitest-environment jsdom
import {
  render,
  fireEvent,
  screen,
  cleanup,
  waitFor,
} from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import { Gate } from "../src/Tickets";
import { api } from "../src/api";
import { renderTicket } from "../src/ticketPdf";

vi.mock("../src/api", () => ({ api: vi.fn() }));
vi.mock("../src/ticketPdf", () => ({ renderTicket: vi.fn() }));
vi.mock("jsqr", () => ({ default: () => ({ data: "scanned-ticket" }) }));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

it("reads a PDF locally and waits for staff confirmation", async () => {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
    getImageData: () => ({ data: new Uint8ClampedArray(4) }),
  });
  render(<Gate />);
  fireEvent.click(screen.getByText("Scan ticket"));
  const picker = screen.getByLabelText("Ticket PDF or QR image");
  expect(picker.accept).toContain("application/pdf");
  expect(picker.accept).toContain("image/*");
  const pdf = new File(["fixture"], "CheckKaro-7-2.pdf", {
    type: "application/pdf",
  });
  fireEvent.change(picker, { target: { files: [pdf] } });
  await waitFor(() =>
    expect(screen.getByLabelText("Ticket code")).toHaveValue("scanned-ticket"),
  );
  expect(renderTicket).toHaveBeenCalledWith(pdf, expect.any(HTMLCanvasElement));
  expect(api).not.toHaveBeenCalled();
});
