import type {
  FindingCategory,
  FindingSeverity,
  FindingStatus,
  PullRequestState,
  ReviewStatus,
} from "../api/types";
import { humanize } from "../format";

type Tone = "slate" | "green" | "red" | "orange" | "amber" | "blue" | "purple";

const TONES: Record<Tone, string> = {
  slate: "bg-slate-100 text-slate-700 ring-slate-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  red: "bg-red-50 text-red-700 ring-red-200",
  orange: "bg-orange-50 text-orange-700 ring-orange-200",
  amber: "bg-amber-50 text-amber-800 ring-amber-200",
  blue: "bg-sky-50 text-sky-700 ring-sky-200",
  purple: "bg-violet-50 text-violet-700 ring-violet-200",
};

export function Badge({ tone = "slate", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

const SEVERITY_TONES: Record<FindingSeverity, Tone> = {
  critical: "red",
  high: "orange",
  medium: "amber",
  low: "blue",
};

const FINDING_STATUS_TONES: Record<FindingStatus, Tone> = {
  open: "amber",
  resolved: "green",
  dismissed: "slate",
};

const PULL_REQUEST_TONES: Record<PullRequestState, Tone> = {
  open: "green",
  closed: "red",
  merged: "purple",
};

const REVIEW_TONES: Record<ReviewStatus, Tone> = {
  in_progress: "blue",
  completed: "green",
};

export const SeverityBadge = ({ severity }: { severity: FindingSeverity }) => (
  <Badge tone={SEVERITY_TONES[severity]}>{humanize(severity)}</Badge>
);

export const CategoryBadge = ({ category }: { category: FindingCategory }) => (
  <Badge>{humanize(category)}</Badge>
);

export const FindingStatusBadge = ({ status }: { status: FindingStatus }) => (
  <Badge tone={FINDING_STATUS_TONES[status]}>{humanize(status)}</Badge>
);

export const PullRequestStateBadge = ({ state }: { state: PullRequestState }) => (
  <Badge tone={PULL_REQUEST_TONES[state]}>{humanize(state)}</Badge>
);

export const ReviewStatusBadge = ({ status }: { status: ReviewStatus }) => (
  <Badge tone={REVIEW_TONES[status]}>{humanize(status)}</Badge>
);
