import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { ApiError } from "../api/client";
import { file, makeComment, makeFinding, makeReview, pullRequest } from "../test/fixtures";
import { ReviewPage } from "./ReviewPage";

vi.mock("../api");
const mockedApi = vi.mocked(api);

function renderPage() {
  render(
    <MemoryRouter initialEntries={["/reviews/20"]}>
      <Routes>
        <Route path="/reviews/:reviewId" element={<ReviewPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

const annotate = (line: string) =>
  screen.findByRole("button", { name: `Annotate src/cache.py line ${line}` });

describe("ReviewPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mockedApi.getReview.mockResolvedValue(makeReview());
    mockedApi.getPullRequest.mockResolvedValue(pullRequest);
    mockedApi.listPullRequestFiles.mockResolvedValue([file]);
  });

  it("loads the review with the diff of its pull request", async () => {
    renderPage();

    expect(await screen.findByRole("heading", { name: "Add widget cache" })).toBeInTheDocument();
    expect(await screen.findByText("LIMIT = 100")).toBeInTheDocument();
    expect(mockedApi.listPullRequestFiles).toHaveBeenCalledWith(10);
    expect(screen.getByRole("button", { name: "Publish to GitHub" })).toBeDisabled();
  });

  it("adds a comment to a specific line", async () => {
    mockedApi.addComment.mockResolvedValue(makeComment({ body: "Why 100?" }));
    renderPage();

    await userEvent.click(await annotate("3 (new)"));
    await userEvent.type(screen.getByPlaceholderText("Comment on this line"), "Why 100?");
    await userEvent.click(screen.getAllByRole("button", { name: "Add comment" })[0]);

    expect(mockedApi.addComment).toHaveBeenCalledWith(20, {
      body: "Why 100?",
      file_path: "src/cache.py",
      line: 3,
      side: "RIGHT",
    });
    expect(await screen.findByText("Why 100?")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Publish to GitHub (1)" })).toBeEnabled();
  });

  it("creates a finding on a line with severity and category", async () => {
    mockedApi.createFinding.mockResolvedValue(makeFinding({ line_start: 3 }));
    renderPage();

    await userEvent.click(await annotate("3 (new)"));
    await userEvent.click(screen.getByRole("tab", { name: "Finding" }));
    await userEvent.type(screen.getByLabelText("Title"), "Unbounded cache growth");
    await userEvent.selectOptions(screen.getByLabelText("Severity"), "high");
    await userEvent.selectOptions(screen.getByLabelText("Category"), "performance");
    await userEvent.click(screen.getByRole("button", { name: "Add finding" }));

    expect(mockedApi.createFinding).toHaveBeenCalledWith(
      20,
      expect.objectContaining({
        title: "Unbounded cache growth",
        severity: "high",
        category: "performance",
        file_path: "src/cache.py",
        line_start: 3,
      }),
    );
    const panel = await screen.findByRole("region", { name: "Findings" });
    expect(within(panel).getByText("Unbounded cache growth")).toBeInTheDocument();
    expect(within(panel).getByText("Findings (1)")).toBeInTheDocument();
  });

  it("only allows comments on removed lines", async () => {
    renderPage();

    await userEvent.click(await annotate("2 (old)"));

    expect(screen.getByRole("tab", { name: "Finding" })).toBeDisabled();
  });

  it("resolves a finding from the side panel", async () => {
    mockedApi.getReview.mockResolvedValue(makeReview({ findings: [makeFinding()] }));
    mockedApi.updateFinding.mockResolvedValue(makeFinding({ status: "resolved" }));
    renderPage();

    const card = await screen.findByRole("article", { name: "Finding: Unbounded cache growth" });
    await userEvent.click(within(card).getByRole("button", { name: "Resolve" }));

    expect(mockedApi.updateFinding).toHaveBeenCalledWith(200, { status: "resolved" });
    expect(await within(card).findByText("Resolved")).toBeInTheDocument();
    expect(within(card).getByRole("button", { name: "Reopen" })).toBeInTheDocument();
  });

  it("publishes pending comments and reports GitHub failures", async () => {
    mockedApi.getReview.mockResolvedValue(makeReview({ comments: [makeComment()] }));
    mockedApi.publishReview.mockRejectedValueOnce(
      new ApiError("GitHub App credentials are not configured.", 503, "github_not_configured"),
    );
    mockedApi.publishReview.mockResolvedValueOnce({
      review: makeReview(),
      published_comments: 1,
    });
    renderPage();
    const publish = await screen.findByRole("button", { name: "Publish to GitHub (1)" });

    await userEvent.click(publish);
    expect(await screen.findByRole("alert")).toHaveTextContent("not configured");

    mockedApi.getReview.mockResolvedValue(
      makeReview({ comments: [makeComment({ published_at: "2026-12-02T10:00:00Z" })] }),
    );
    await userEvent.click(publish);
    expect(await screen.findByText("Published 1 comment(s) to GitHub.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Publish to GitHub" })).toBeDisabled();
  });

  it("locks a completed review", async () => {
    mockedApi.updateReview.mockResolvedValue(makeReview({ status: "completed" }));
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "Complete review" }));

    expect(mockedApi.updateReview).toHaveBeenCalledWith(20, { status: "completed" });
    expect(await screen.findByRole("button", { name: "Reopen review" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Annotate/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add comment" })).not.toBeInTheDocument();
  });

  it("warns when the pull request has moved past the reviewed commit", async () => {
    mockedApi.getPullRequest.mockResolvedValue({ ...pullRequest, head_sha: "b".repeat(40) });
    renderPage();

    expect(await screen.findByText(/has new commits since this review started/)).toBeInTheDocument();
  });
});
