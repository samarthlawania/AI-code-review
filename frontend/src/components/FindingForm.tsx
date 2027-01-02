import { useState, type FormEvent } from "react";
import { toApiError } from "../api/client";
import {
  FINDING_CATEGORIES,
  FINDING_SEVERITIES,
  type FindingCategory,
  type FindingCreate,
  type FindingSeverity,
} from "../api/types";
import { humanize } from "../format";
import { ErrorAlert } from "./Feedback";

interface FindingFormProps {
  /** Pre-set location, e.g. the diff line the reviewer clicked. */
  location?: { filePath: string; line: number };
  onSubmit: (finding: FindingCreate) => Promise<unknown>;
  onCancel?: () => void;
}

export function FindingForm({ location, onSubmit, onCancel }: FindingFormProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<FindingCategory>("bug");
  const [severity, setSeverity] = useState<FindingSeverity>("medium");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!title.trim()) {
      setError("A title is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({
        title: title.trim(),
        description: description.trim() || null,
        category,
        severity,
        file_path: location?.filePath ?? null,
        line_start: location?.line ?? null,
      });
      setTitle("");
      setDescription("");
    } catch (cause) {
      setError(toApiError(cause).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3" aria-label="New finding">
      {error && <ErrorAlert message={error} />}
      <div>
        <label className="label" htmlFor="finding-title">
          Title
        </label>
        <input
          id="finding-title"
          className="input"
          value={title}
          maxLength={200}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="What is wrong?"
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label" htmlFor="finding-category">
            Category
          </label>
          <select
            id="finding-category"
            className="input"
            value={category}
            onChange={(event) => setCategory(event.target.value as FindingCategory)}
          >
            {FINDING_CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {humanize(value)}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="finding-severity">
            Severity
          </label>
          <select
            id="finding-severity"
            className="input"
            value={severity}
            onChange={(event) => setSeverity(event.target.value as FindingSeverity)}
          >
            {FINDING_SEVERITIES.map((value) => (
              <option key={value} value={value}>
                {humanize(value)}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div>
        <label className="label" htmlFor="finding-description">
          Description
        </label>
        <textarea
          id="finding-description"
          className="input"
          rows={3}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="Explain the impact and a suggested fix (optional)"
        />
      </div>
      <div className="flex justify-end gap-2">
        {onCancel && (
          <button type="button" className="btn" onClick={onCancel}>
            Cancel
          </button>
        )}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Saving…" : "Add finding"}
        </button>
      </div>
    </form>
  );
}
