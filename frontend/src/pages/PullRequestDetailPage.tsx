import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { toApiError } from "../api/client";
import type { PullRequest } from "../api/types";
import { Badge, PullRequestStateBadge } from "../components/Badge";
import { DiffViewer } from "../components/DiffViewer";
import { AsyncView, EmptyState, ErrorAlert } from "../components/Feedback";
import { FileList } from "../components/FileList";
import { PageHeader } from "../components/PageHeader";
import { ReviewTable } from "../components/ReviewTable";
import { formatDate, shortSha } from "../format";
import { useAsync } from "../hooks/useAsync";

const REVIEWER_KEY = "code-review.reviewer";

function StartReviewForm({ pullRequest }: { pullRequest: PullRequest }) {
  const navigate = useNavigate();
  const [reviewer, setReviewer] = useState(() => localStorage.getItem(REVIEWER_KEY) ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!reviewer.trim()) {
      setError("Enter your name to start a review.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const review = await api.createReview(pullRequest.id, { reviewer: reviewer.trim() });
      localStorage.setItem(REVIEWER_KEY, reviewer.trim());
      navigate(`/reviews/${review.id}`);
    } catch (cause) {
      setError(toApiError(cause).message);
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="card space-y-3 p-4" aria-label="Start review">
      <h2 className="text-sm font-semibold text-slate-900">Start a review</h2>
      {error && <ErrorAlert message={error} />}
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-48 flex-1">
          <label className="label" htmlFor="reviewer">
            Reviewer
          </label>
          <input
            id="reviewer"
            className="input"
            placeholder="Your name"
            maxLength={100}
            value={reviewer}
            onChange={(event) => setReviewer(event.target.value)}
          />
        </div>
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Starting…" : "Start review"}
        </button>
      </div>
    </form>
  );
}

export function PullRequestDetailPage() {
  const pullRequestId = Number(useParams().pullRequestId);
  const pullRequest = useAsync(() => api.getPullRequest(pullRequestId), [pullRequestId]);
  const files = useAsync(() => api.listPullRequestFiles(pullRequestId), [pullRequestId]);
  const reviews = useAsync(
    () => api.listReviews({ pull_request_id: pullRequestId }),
    [pullRequestId],
  );
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);

  async function refresh() {
    setRefreshing(true);
    setRefreshError(null);
    try {
      pullRequest.setData(await api.getPullRequest(pullRequestId, true));
      files.reload();
    } catch (cause) {
      setRefreshError(toApiError(cause).message);
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <AsyncView state={pullRequest}>
      {(data) => (
        <>
          <PageHeader
            crumbs={[
              { label: "Repositories", to: "/repositories" },
              { label: data.repository_full_name, to: `/repositories/${data.repository_id}` },
              { label: `#${data.number}` },
            ]}
            title={
              <>
                {data.title} <span className="font-normal text-slate-400">#{data.number}</span>
              </>
            }
            subtitle={
              <span className="flex flex-wrap items-center gap-2">
                <PullRequestStateBadge state={data.state} />
                {data.is_draft && <Badge>Draft</Badge>}
                <span>
                  {data.author_login ?? "unknown"} wants to merge{" "}
                  <span className="font-mono">{data.head_ref}</span> into{" "}
                  <span className="font-mono">{data.base_ref}</span>
                </span>
                <span>· head {shortSha(data.head_sha)}</span>
                <span>· updated {formatDate(data.github_updated_at)}</span>
              </span>
            }
            actions={
              <>
                <a className="btn" href={data.html_url} target="_blank" rel="noreferrer">
                  Open on GitHub
                </a>
                <button type="button" className="btn" disabled={refreshing} onClick={refresh}>
                  {refreshing ? "Refreshing…" : "Refresh from GitHub"}
                </button>
              </>
            }
          />
          {refreshError && (
            <div className="mb-4">
              <ErrorAlert message={refreshError} />
            </div>
          )}
          {data.body && (
            <p className="card mb-6 max-h-60 overflow-y-auto whitespace-pre-wrap p-4 text-sm text-slate-700">
              {data.body}
            </p>
          )}

          <section className="mb-8 grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-1">
              <StartReviewForm pullRequest={data} />
            </div>
            <div className="lg:col-span-2">
              <AsyncView state={reviews}>
                {(items) =>
                  items.length === 0 ? (
                    <EmptyState title="This pull request has not been reviewed yet" />
                  ) : (
                    <ReviewTable reviews={items} />
                  )
                }
              </AsyncView>
            </div>
          </section>

          <h2 className="mb-3 text-sm font-semibold text-slate-900">Code changes</h2>
          <AsyncView state={files}>
            {(items) =>
              items.length === 0 ? (
                <EmptyState title="No changed files" />
              ) : (
                <div className="grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
                  <div className="lg:sticky lg:top-4 lg:self-start">
                    <FileList files={items} />
                  </div>
                  <DiffViewer files={items} />
                </div>
              )
            }
          </AsyncView>
        </>
      )}
    </AsyncView>
  );
}
