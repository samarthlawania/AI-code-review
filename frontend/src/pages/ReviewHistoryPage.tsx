import { useState } from "react";
import { api } from "../api";
import type { ReviewStatus } from "../api/types";
import { AsyncView, EmptyState } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { ReviewTable } from "../components/ReviewTable";
import { useAsync } from "../hooks/useAsync";

export function ReviewHistoryPage() {
  const [status, setStatus] = useState<ReviewStatus | "">("");
  const reviews = useAsync(() => api.listReviews(status ? { status } : {}), [status]);

  return (
    <>
      <PageHeader
        title="Review history"
        subtitle="Every manual review session, newest first."
        actions={
          <select
            aria-label="Filter by status"
            className="input w-44"
            value={status}
            onChange={(event) => setStatus(event.target.value as ReviewStatus | "")}
          >
            <option value="">All statuses</option>
            <option value="in_progress">In progress</option>
            <option value="completed">Completed</option>
          </select>
        }
      />
      <AsyncView state={reviews}>
        {(items) =>
          items.length === 0 ? (
            <EmptyState title="No reviews found">
              Start a review from a pull request to see it here.
            </EmptyState>
          ) : (
            <ReviewTable reviews={items} />
          )
        }
      </AsyncView>
    </>
  );
}
