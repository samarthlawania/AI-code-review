import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { toApiError } from "../api/client";
import type {
  Finding,
  FindingCreate,
  FindingStatus,
  ReviewComment,
  ReviewDetail,
} from "../api/types";
import { Badge, ReviewStatusBadge } from "../components/Badge";
import { CommentForm } from "../components/CommentForm";
import { DiffViewer, InlineComment, type LineTarget } from "../components/DiffViewer";
import { AsyncView, EmptyState, ErrorAlert, Notice } from "../components/Feedback";
import { FileList } from "../components/FileList";
import { FindingCard } from "../components/FindingCard";
import { FindingForm } from "../components/FindingForm";
import { PageHeader } from "../components/PageHeader";
import { formatDate, shortSha } from "../format";
import { useAsync } from "../hooks/useAsync";

type ComposerMode = "comment" | "finding";

function LineComposer({
  target,
  onComment,
  onFinding,
  onCancel,
}: {
  target: LineTarget;
  onComment: (body: string) => Promise<unknown>;
  onFinding: (finding: FindingCreate) => Promise<unknown>;
  onCancel: () => void;
}) {
  const [mode, setMode] = useState<ComposerMode>("comment");
  // Findings describe the new version of the code, so they need a line that exists in it.
  const canAddFinding = target.side === "RIGHT";
  const activeMode = canAddFinding ? mode : "comment";

  return (
    <div className="rounded-md border border-indigo-200 bg-indigo-50/40 p-3">
      <div className="mb-3 flex items-center gap-1" role="tablist" aria-label="Annotation type">
        {(["comment", "finding"] as const).map((value) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={activeMode === value}
            disabled={value === "finding" && !canAddFinding}
            title={
              value === "finding" && !canAddFinding
                ? "Findings can only be attached to lines of the new version"
                : undefined
            }
            className={`btn px-2.5 py-1 text-xs ${activeMode === value ? "btn-primary" : ""}`}
            onClick={() => setMode(value)}
          >
            {value === "comment" ? "Comment" : "Finding"}
          </button>
        ))}
        <span className="ml-2 font-mono text-xs text-slate-500">
          {target.filePath}:{target.line} ({target.side === "LEFT" ? "old" : "new"})
        </span>
      </div>
      {activeMode === "comment" ? (
        <CommentForm onSubmit={onComment} onCancel={onCancel} placeholder="Comment on this line" />
      ) : (
        <FindingForm
          location={{ filePath: target.filePath, line: target.line }}
          onSubmit={onFinding}
          onCancel={onCancel}
        />
      )}
    </div>
  );
}

function SummaryEditor({
  review,
  locked,
  onSave,
}: {
  review: ReviewDetail;
  locked: boolean;
  onSave: (summary: string) => Promise<void>;
}) {
  const [summary, setSummary] = useState(review.summary ?? "");
  const [saving, setSaving] = useState(false);
  useEffect(() => setSummary(review.summary ?? ""), [review.summary]);
  const dirty = summary !== (review.summary ?? "");

  return (
    <section className="card p-4">
      <label className="label" htmlFor="review-summary">
        Review summary
      </label>
      <textarea
        id="review-summary"
        className="input"
        rows={3}
        disabled={locked}
        value={summary}
        onChange={(event) => setSummary(event.target.value)}
        placeholder="Overall assessment (included when the review is first published to GitHub)"
      />
      {!locked && (
        <div className="mt-2 flex justify-end">
          <button
            type="button"
            className="btn"
            disabled={!dirty || saving}
            onClick={async () => {
              setSaving(true);
              await onSave(summary);
              setSaving(false);
            }}
          >
            {saving ? "Saving…" : "Save summary"}
          </button>
        </div>
      )}
    </section>
  );
}

export function ReviewPage() {
  const reviewId = Number(useParams().reviewId);
  const review = useAsync(() => api.getReview(reviewId), [reviewId]);
  const pullRequestId = review.data?.pull_request_id;
  const pullRequest = useAsync(
    () => (pullRequestId ? api.getPullRequest(pullRequestId) : Promise.resolve(undefined)),
    [pullRequestId],
  );
  const files = useAsync(
    () => (pullRequestId ? api.listPullRequestFiles(pullRequestId) : Promise.resolve(undefined)),
    [pullRequestId],
  );

  const [selectedLine, setSelectedLine] = useState<LineTarget | null>(null);
  const [showGeneralFindingForm, setShowGeneralFindingForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const patchReview = (change: (current: ReviewDetail) => ReviewDetail) =>
    review.setData((current) => (current ? change(current) : current));

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
    } catch (cause) {
      setError(toApiError(cause).message);
    } finally {
      setBusy(false);
    }
  }

  async function addComment(body: string, target: LineTarget | null) {
    const comment = await api.addComment(reviewId, {
      body,
      file_path: target?.filePath ?? null,
      line: target?.line ?? null,
      side: target?.side,
    });
    patchReview((current) => ({
      ...current,
      comments: [...current.comments, comment],
      comment_count: current.comment_count + 1,
    }));
    setSelectedLine(null);
  }

  async function addFinding(data: FindingCreate) {
    const finding = await api.createFinding(reviewId, data);
    patchReview((current) => ({
      ...current,
      findings: [...current.findings, finding],
      finding_count: current.finding_count + 1,
      open_finding_count: current.open_finding_count + 1,
    }));
    setSelectedLine(null);
    setShowGeneralFindingForm(false);
  }

  const changeFindingStatus = (finding: Finding, status: FindingStatus) =>
    run(async () => {
      const updated = await api.updateFinding(finding.id, { status });
      patchReview((current) => ({
        ...current,
        findings: current.findings.map((item) => (item.id === updated.id ? updated : item)),
      }));
    });

  const deleteFinding = (finding: Finding) => {
    if (!window.confirm(`Delete the finding "${finding.title}"?`)) return;
    void run(async () => {
      await api.deleteFinding(finding.id);
      patchReview((current) => ({
        ...current,
        findings: current.findings.filter((item) => item.id !== finding.id),
      }));
    });
  };

  const saveSummary = (summary: string) =>
    run(async () => {
      review.setData(await api.updateReview(reviewId, { summary: summary.trim() || null }));
    });

  const setStatus = (status: ReviewDetail["status"]) =>
    run(async () => {
      review.setData(await api.updateReview(reviewId, { status }));
      setSelectedLine(null);
    });

  const publish = () =>
    run(async () => {
      const result = await api.publishReview(reviewId);
      review.setData(await api.getReview(reviewId));
      setNotice(`Published ${result.published_comments} comment(s) to GitHub.`);
    });

  return (
    <AsyncView state={review}>
      {(data) => {
        const locked = data.status === "completed";
        const generalComments = data.comments.filter((comment) => comment.file_path === null);
        const pendingComments = data.comments.filter((comment) => !comment.published_at).length;
        const headMoved =
          pullRequest.data !== undefined && pullRequest.data.head_sha !== data.head_sha;

        return (
          <>
            <PageHeader
              crumbs={[
                { label: "Review history", to: "/reviews" },
                {
                  label: `${data.repository_full_name}#${data.pull_request_number}`,
                  to: `/pull-requests/${data.pull_request_id}`,
                },
                { label: `Review #${data.id}` },
              ]}
              title={data.pull_request_title}
              subtitle={
                <span className="flex flex-wrap items-center gap-2">
                  <ReviewStatusBadge status={data.status} />
                  {data.published_at && <Badge tone="purple">Published</Badge>}
                  <span>
                    Review #{data.id} by {data.reviewer} · commit {shortSha(data.head_sha)} ·
                    started {formatDate(data.created_at)}
                  </span>
                  {data.github_review_url && (
                    <a
                      href={data.github_review_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-indigo-600 hover:underline"
                    >
                      View on GitHub
                    </a>
                  )}
                </span>
              }
              actions={
                <>
                  <button
                    type="button"
                    className="btn"
                    disabled={busy || pendingComments === 0}
                    onClick={publish}
                    title="Send unpublished comments to the GitHub pull request"
                  >
                    Publish to GitHub{pendingComments > 0 ? ` (${pendingComments})` : ""}
                  </button>
                  {locked ? (
                    <button type="button" className="btn" disabled={busy} onClick={() => setStatus("in_progress")}>
                      Reopen review
                    </button>
                  ) : (
                    <button type="button" className="btn btn-primary" disabled={busy} onClick={() => setStatus("completed")}>
                      Complete review
                    </button>
                  )}
                </>
              }
            />

            <div className="mb-4 space-y-2">
              {error && <ErrorAlert message={error} />}
              {notice && <Notice>{notice}</Notice>}
              {headMoved && (
                <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
                  The pull request has new commits since this review started at{" "}
                  {shortSha(data.head_sha)}. The diff below shows the latest changes;{" "}
                  <Link to={`/pull-requests/${data.pull_request_id}`} className="underline">
                    start a new review
                  </Link>{" "}
                  to comment on them.
                </div>
              )}
            </div>

            <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
              <div className="min-w-0 space-y-4">
                <SummaryEditor review={data} locked={locked} onSave={saveSummary} />
                <AsyncView state={files}>
                  {(items) =>
                    !items || items.length === 0 ? (
                      <EmptyState title="No changed files" />
                    ) : (
                      <>
                        <FileList files={items} />
                        <DiffViewer
                          files={items}
                          comments={data.comments}
                          findings={data.findings}
                          onSelectLine={locked ? undefined : setSelectedLine}
                          selectedLine={selectedLine}
                          lineForm={
                            selectedLine && (
                              <LineComposer
                                key={`${selectedLine.filePath}:${selectedLine.side}:${selectedLine.line}`}
                                target={selectedLine}
                                onComment={(body) => addComment(body, selectedLine)}
                                onFinding={addFinding}
                                onCancel={() => setSelectedLine(null)}
                              />
                            )
                          }
                        />
                      </>
                    )
                  }
                </AsyncView>
              </div>

              <aside className="space-y-6">
                <section aria-label="Findings">
                  <div className="mb-2 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-900">
                      Findings ({data.findings.length})
                    </h2>
                    {!locked && (
                      <button
                        type="button"
                        className="btn px-2 py-1 text-xs"
                        onClick={() => setShowGeneralFindingForm((value) => !value)}
                      >
                        {showGeneralFindingForm ? "Close" : "Add general finding"}
                      </button>
                    )}
                  </div>
                  <div className="space-y-2">
                    {showGeneralFindingForm && !locked && (
                      <div className="card p-3">
                        <FindingForm
                          onSubmit={addFinding}
                          onCancel={() => setShowGeneralFindingForm(false)}
                        />
                      </div>
                    )}
                    {data.findings.length === 0 && !showGeneralFindingForm && (
                      <p className="text-sm text-slate-500">
                        No findings yet. Hover a diff line and press + to record one.
                      </p>
                    )}
                    {data.findings.map((finding) => (
                      <FindingCard
                        key={finding.id}
                        finding={finding}
                        disabled={busy}
                        onStatusChange={changeFindingStatus}
                        onDelete={deleteFinding}
                      />
                    ))}
                  </div>
                </section>

                <section aria-label="General comments">
                  <h2 className="mb-2 text-sm font-semibold text-slate-900">
                    General comments ({generalComments.length})
                  </h2>
                  <div className="space-y-2">
                    {generalComments.map((comment: ReviewComment) => (
                      <InlineComment key={comment.id} comment={comment} />
                    ))}
                    {!locked && (
                      <CommentForm
                        onSubmit={(body) => addComment(body, null)}
                        placeholder="Comment on the pull request as a whole"
                      />
                    )}
                  </div>
                </section>
              </aside>
            </div>
          </>
        );
      }}
    </AsyncView>
  );
}
