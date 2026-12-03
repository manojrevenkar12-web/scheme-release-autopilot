import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import fixture from "../test/report.fixture.json";
import { App } from "./App";

function serve(body: unknown, ok = true) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve({ ok, status: ok ? 200 : 500, json: () => Promise.resolve(body) })),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("console", () => {
  it("loads, then shows a release as a ledger of change items with the first item open", async () => {
    serve(fixture);
    render(<App />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading the report");
    const ledger = await screen.findByRole("table", { name: /Change items in SWIFT CBPR\+/ });
    expect(within(ledger).getAllByRole("button")).toHaveLength(6);
    expect(screen.getByRole("heading", { name: /The rulebook sentence/ })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Impacted modules, read from the code" })).toBeInTheDocument();
  });

  it("opens another change item and switches release", async () => {
    serve(fixture);
    render(<App />);
    const ledger = await screen.findByRole("table", { name: /Change items in/ });
    const third = within(ledger).getAllByRole("button")[2];
    if (!third) throw new Error("expected three items");
    await userEvent.click(third);
    expect(third).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: "Iberpay SNCE 2027" }));
    expect(await screen.findByRole("table", { name: /Change items in Iberpay SNCE 2027/ })).toBeInTheDocument();
  });

  it("shows the readiness pack and the held-out results, or an empty state before the held-out run", async () => {
    serve({ ...fixture, heldout: null });
    render(<App />);
    expect(await screen.findByRole("heading", { name: /On hold|Ready for the change board/ })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: /Seeds 11, 12, 13/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Held-out seeds, run once" }));
    expect(screen.getByText("The held-out seeds have not been run")).toBeInTheDocument();
  });

  it("explains a failed load and offers to try again", async () => {
    serve({}, false);
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 500");
    expect(screen.getByRole("button", { name: "Load the report again" })).toBeInTheDocument();
  });
});
