import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { FindingForm } from "./FindingForm";

describe("FindingForm", () => {
  it("submits the finding with its category, severity and location", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<FindingForm location={{ filePath: "src/db.py", line: 12 }} onSubmit={onSubmit} />);

    await userEvent.type(screen.getByLabelText("Title"), "  SQL injection ");
    await userEvent.selectOptions(screen.getByLabelText("Category"), "security");
    await userEvent.selectOptions(screen.getByLabelText("Severity"), "critical");
    await userEvent.type(screen.getByLabelText("Description"), "Use bound parameters.");
    await userEvent.click(screen.getByRole("button", { name: "Add finding" }));

    expect(onSubmit).toHaveBeenCalledWith({
      title: "SQL injection",
      description: "Use bound parameters.",
      category: "security",
      severity: "critical",
      file_path: "src/db.py",
      line_start: 12,
    });
    expect(screen.getByLabelText("Title")).toHaveValue("");
  });

  it("offers every category and severity", () => {
    render(<FindingForm onSubmit={vi.fn()} />);

    const options = (label: string) =>
      Array.from(screen.getByLabelText<HTMLSelectElement>(label).options).map(
        (option) => option.text,
      );
    expect(options("Category")).toEqual(["Bug", "Security", "Performance", "Code quality"]);
    expect(options("Severity")).toEqual(["Critical", "High", "Medium", "Low"]);
  });

  it("requires a title", async () => {
    const onSubmit = vi.fn();
    render(<FindingForm onSubmit={onSubmit} />);

    await userEvent.click(screen.getByRole("button", { name: "Add finding" }));

    expect(screen.getByRole("alert")).toHaveTextContent("A title is required.");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("shows API errors and keeps the input", async () => {
    const onSubmit = vi.fn().mockRejectedValue(new ApiError("Review is completed.", 409, "conflict"));
    render(<FindingForm onSubmit={onSubmit} />);

    await userEvent.type(screen.getByLabelText("Title"), "Bug");
    await userEvent.click(screen.getByRole("button", { name: "Add finding" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Review is completed.");
    expect(screen.getByLabelText("Title")).toHaveValue("Bug");
  });
});
