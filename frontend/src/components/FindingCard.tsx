import { Link } from "react-router-dom";
import type { Finding, FindingStatus } from "../api/types";
import { CategoryBadge, FindingStatusBadge, SeverityBadge } from "./Badge";

export function FindingLocation({ finding }: { finding: Finding }) {
  if (!finding.file_path) return <span className="text-slate-400">General</span>;
  const lines =
    finding.line_start === null
      ? ""
      : finding.line_end && finding.line_end !== finding.line_start
        ? `:${finding.line_start}-${finding.line_end}`
        : `:${finding.line_start}`;
  return (
    <span className="break-all font-mono text-xs text-slate-600">
      {finding.file_path}
      {lines}
    </span>
  );
}

interface FindingActionsProps {
  finding: Finding;
  onStatusChange: (finding: Finding, status: FindingStatus) => void;
  onDelete?: (finding: Finding) => void;
  disabled?: boolean;
}

export function FindingActions({
  finding,
  onStatusChange,
  onDelete,
  disabled,
}: FindingActionsProps) {
  const action = (label: string, status: FindingStatus) => (
    <button
      type="button"
      className="btn px-2 py-1 text-xs"
      disabled={disabled}
      onClick={() => onStatusChange(finding, status)}
    >
      {label}
    </button>
  );
  return (
    <div className="flex flex-wrap gap-1.5">
      {finding.status === "open" ? (
        <>
          {action("Resolve", "resolved")}
          {action("Dismiss", "dismissed")}
        </>
      ) : (
        action("Reopen", "open")
      )}
      {onDelete && (
        <button
          type="button"
          className="btn btn-danger px-2 py-1 text-xs"
          disabled={disabled}
          onClick={() => onDelete(finding)}
        >
          Delete
        </button>
      )}
    </div>
  );
}

export function FindingCard({
  finding,
  showReviewLink = false,
  ...actions
}: FindingActionsProps & { showReviewLink?: boolean }) {
  return (
    <article className="card p-3" aria-label={`Finding: ${finding.title}`}>
      <header className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-slate-900">{finding.title}</h3>
        <SeverityBadge severity={finding.severity} />
        <CategoryBadge category={finding.category} />
        <FindingStatusBadge status={finding.status} />
      </header>
      <div className="mt-1">
        <FindingLocation finding={finding} />
      </div>
      {finding.description && (
        <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{finding.description}</p>
      )}
      <footer className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <FindingActions finding={finding} {...actions} />
        {showReviewLink && (
          <Link
            to={`/reviews/${finding.review_session_id}`}
            className="text-xs font-medium text-indigo-600 hover:underline"
          >
            Review #{finding.review_session_id}
          </Link>
        )}
      </footer>
    </article>
  );
}
