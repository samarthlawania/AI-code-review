import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { binaryFile, file, makeComment, makeFinding } from "../test/fixtures";
import { DiffViewer } from "./DiffViewer";

describe("DiffViewer", () => {
  it("renders files, hunks and numbered lines", () => {
    render(<DiffViewer files={[file, binaryFile]} />);

    expect(screen.getByRole("heading", { name: "src/cache.py" })).toBeInTheDocument();
    expect(screen.getByText("@@ -1,3 +1,4 @@")).toBeInTheDocument();
    const added = screen.getByText("LIMIT = 100").closest("tr")!;
    expect(added).toHaveClass("bg-emerald-50");
    expect(within(added).getByText("3")).toBeInTheDocument();
    expect(screen.getByText("CACHE = {}").closest("tr")).toHaveClass("bg-red-50");
    expect(screen.getByText(/No textual diff available/)).toBeInTheDocument();
  });

  it("is read-only unless a line handler is provided", () => {
    render(<DiffViewer files={[file]} />);

    expect(screen.queryByRole("button", { name: /Annotate/ })).not.toBeInTheDocument();
  });

  it("reports the clicked line with the side it belongs to", async () => {
    const onSelectLine = vi.fn();
    render(<DiffViewer files={[file]} onSelectLine={onSelectLine} />);

    await userEvent.click(
      screen.getByRole("button", { name: "Annotate src/cache.py line 3 (new)" }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Annotate src/cache.py line 2 (old)" }),
    );

    expect(onSelectLine.mock.calls).toEqual([
      [{ filePath: "src/cache.py", line: 3, side: "RIGHT" }],
      [{ filePath: "src/cache.py", line: 2, side: "LEFT" }],
    ]);
  });

  it("shows comments, findings and the line form under their lines", () => {
    render(
      <DiffViewer
        files={[file]}
        comments={[makeComment(), makeComment({ id: 101, body: "Other file", file_path: "x.py" })]}
        findings={[makeFinding()]}
        selectedLine={{ filePath: "src/cache.py", line: 3, side: "RIGHT" }}
        lineForm={<div>line form</div>}
      />,
    );

    const commentRow = screen.getByText("Consider an LRU here.").closest("tr")!;
    expect(commentRow.previousElementSibling).toHaveTextContent("LIMIT = 100");
    expect(within(commentRow).getByText("line form")).toBeInTheDocument();
    expect(within(commentRow).getByText("Pending")).toBeInTheDocument();

    const findingRow = screen.getByText("Unbounded cache growth").closest("tr")!;
    expect(findingRow.previousElementSibling).toHaveTextContent("CACHE: dict = {}");
    expect(within(findingRow).getByText("High")).toBeInTheDocument();
    expect(screen.queryByText("Other file")).not.toBeInTheDocument();
  });

  it("collapses a file", async () => {
    render(<DiffViewer files={[file]} />);

    await userEvent.click(screen.getByRole("button", { name: "Collapse src/cache.py" }));

    expect(screen.queryByText("LIMIT = 100")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Expand src/cache.py" })).toBeInTheDocument();
  });
});
