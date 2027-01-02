import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { ApiError } from "../api/client";
import { repository } from "../test/fixtures";
import { RepositoriesPage } from "./RepositoriesPage";

vi.mock("../api");
const mockedApi = vi.mocked(api);

function renderPage() {
  render(
    <MemoryRouter>
      <RepositoriesPage />
    </MemoryRouter>,
  );
}

describe("RepositoriesPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mockedApi.listRepositories.mockResolvedValue([]);
  });

  it("lists connected repositories", async () => {
    mockedApi.listRepositories.mockResolvedValue([repository]);
    renderPage();

    const link = await screen.findByRole("link", { name: "acme/widgets" });
    expect(link).toHaveAttribute("href", "/repositories/1");
    expect(screen.getByText("Widget factory")).toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    renderPage();

    expect(await screen.findByText("No repositories connected")).toBeInTheDocument();
  });

  it("connects a repository, synchronizes it and reloads the list", async () => {
    mockedApi.createRepository.mockResolvedValue(repository);
    mockedApi.syncRepository.mockResolvedValue({ repository, pull_requests_synced: 3 });
    renderPage();
    await screen.findByText("No repositories connected");

    await userEvent.type(screen.getByLabelText("Repository"), "acme/widgets");
    await userEvent.type(screen.getByLabelText("Installation ID (optional)"), "42");
    await userEvent.click(screen.getByRole("button", { name: "Connect" }));

    expect(await screen.findByText(/synchronized 3 pull requests/)).toBeInTheDocument();
    expect(mockedApi.createRepository).toHaveBeenCalledWith({
      full_name: "acme/widgets",
      installation_id: 42,
    });
    expect(mockedApi.syncRepository).toHaveBeenCalledWith(1);
    expect(mockedApi.listRepositories).toHaveBeenCalledTimes(2);
  });

  it("rejects malformed names without calling the API", async () => {
    renderPage();

    await userEvent.type(screen.getByLabelText("Repository"), "not-a-repository");
    await userEvent.click(screen.getByRole("button", { name: "Connect" }));

    expect(screen.getByRole("alert")).toHaveTextContent("owner/name");
    expect(mockedApi.createRepository).not.toHaveBeenCalled();
  });

  it("shows the API error for a duplicate repository", async () => {
    mockedApi.createRepository.mockRejectedValue(
      new ApiError("Repository 'acme/widgets' is already connected.", 409, "conflict"),
    );
    renderPage();

    await userEvent.type(screen.getByLabelText("Repository"), "acme/widgets");
    await userEvent.click(screen.getByRole("button", { name: "Connect" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("already connected");
    expect(mockedApi.syncRepository).not.toHaveBeenCalled();
  });

  it("shows a load failure with a retry", async () => {
    mockedApi.listRepositories.mockRejectedValueOnce(new ApiError("API down", 500, "internal_error"));
    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent("API down");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("No repositories connected")).toBeInTheDocument();
  });
});
