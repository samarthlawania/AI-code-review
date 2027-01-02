import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { makeFinding } from "../test/fixtures";
import { FindingsPage } from "./FindingsPage";

vi.mock("../api");
const mockedApi = vi.mocked(api);

function renderPage() {
  render(
    <MemoryRouter>
      <FindingsPage />
    </MemoryRouter>,
  );
}

describe("FindingsPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mockedApi.listFindings.mockResolvedValue([makeFinding()]);
  });

  it("shows open findings with severity, category, status and location", async () => {
    renderPage();

    const row = (await screen.findByRole("link", { name: "Unbounded cache growth" })).closest("tr")!;
    expect(mockedApi.listFindings).toHaveBeenCalledWith({ status: "open" });
    expect(within(row).getByText("High")).toBeInTheDocument();
    expect(within(row).getByText("Performance")).toBeInTheDocument();
    expect(within(row).getByText("Open")).toBeInTheDocument();
    expect(within(row).getByText("src/cache.py:2")).toBeInTheDocument();
    expect(within(row).getByRole("link", { name: "acme/widgets#7" })).toHaveAttribute(
      "href",
      "/pull-requests/10",
    );
  });

  it("refetches when filters change", async () => {
    renderPage();
    await screen.findByText("Unbounded cache growth");

    await userEvent.selectOptions(screen.getByLabelText("Filter by severities"), "critical");
    await userEvent.selectOptions(screen.getByLabelText("Filter by statuses"), "");

    await waitFor(() =>
      expect(mockedApi.listFindings).toHaveBeenLastCalledWith({
        status: undefined,
        severity: "critical",
      }),
    );
  });

  it("resolves a finding and reloads", async () => {
    mockedApi.updateFinding.mockResolvedValue(makeFinding({ status: "resolved" }));
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "Resolve" }));

    expect(mockedApi.updateFinding).toHaveBeenCalledWith(200, { status: "resolved" });
    await waitFor(() => expect(mockedApi.listFindings).toHaveBeenCalledTimes(2));
  });

  it("offers to reopen closed findings", async () => {
    mockedApi.listFindings.mockResolvedValue([makeFinding({ status: "dismissed" })]);
    renderPage();

    expect(await screen.findByRole("button", { name: "Reopen" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Resolve" })).not.toBeInTheDocument();
  });
});
