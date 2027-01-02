import { useState, type FormEvent } from "react";
import { toApiError } from "../api/client";
import { ErrorAlert } from "./Feedback";

interface CommentFormProps {
  onSubmit: (body: string) => Promise<unknown>;
  onCancel?: () => void;
  placeholder?: string;
}

export function CommentForm({
  onSubmit,
  onCancel,
  placeholder = "Leave a comment",
}: CommentFormProps) {
  const [body, setBody] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!body.trim()) {
      setError("A comment cannot be empty.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(body.trim());
      setBody("");
    } catch (cause) {
      setError(toApiError(cause).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-2" aria-label="New comment">
      {error && <ErrorAlert message={error} />}
      <textarea
        aria-label="Comment"
        className="input"
        rows={3}
        value={body}
        onChange={(event) => setBody(event.target.value)}
        placeholder={placeholder}
      />
      <div className="flex justify-end gap-2">
        {onCancel && (
          <button type="button" className="btn" onClick={onCancel}>
            Cancel
          </button>
        )}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Saving…" : "Add comment"}
        </button>
      </div>
    </form>
  );
}
