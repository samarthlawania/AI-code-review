export type PullRequestState = "open" | "closed" | "merged";
export type ReviewStatus = "in_progress" | "completed";
export type FindingCategory = "bug" | "security" | "performance" | "code_quality";
export type FindingSeverity = "critical" | "high" | "medium" | "low";
export type FindingStatus = "open" | "resolved" | "dismissed";
export type DiffSide = "LEFT" | "RIGHT";

export const FINDING_CATEGORIES: FindingCategory[] = [
  "bug",
  "security",
  "performance",
  "code_quality",
];
export const FINDING_SEVERITIES: FindingSeverity[] = ["critical", "high", "medium", "low"];
export const FINDING_STATUSES: FindingStatus[] = ["open", "resolved", "dismissed"];

export interface Repository {
  id: number;
  github_repo_id: number | null;
  installation_id: number | null;
  name: string;
  full_name: string;
  html_url: string;
  description: string | null;
  default_branch: string;
  is_private: boolean;
  is_active: boolean;
  last_synced_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RepositoryCreate {
  full_name: string;
  installation_id?: number | null;
}

export interface RepositoryUpdate {
  installation_id?: number | null;
  default_branch?: string;
  description?: string | null;
  is_active?: boolean;
}

export interface RepositorySyncResult {
  repository: Repository;
  pull_requests_synced: number;
}

export interface PullRequest {
  id: number;
  repository_id: number;
  repository_full_name: string;
  number: number;
  title: string;
  body: string | null;
  state: PullRequestState;
  is_draft: boolean;
  author_login: string | null;
  html_url: string;
  head_ref: string;
  head_sha: string;
  base_ref: string;
  additions: number | null;
  deletions: number | null;
  changed_files: number | null;
  github_created_at: string | null;
  github_updated_at: string | null;
  merged_at: string | null;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DiffLine {
  type: "context" | "addition" | "deletion";
  content: string;
  old_line: number | null;
  new_line: number | null;
}

export interface DiffHunk {
  header: string;
  old_start: number;
  old_lines: number;
  new_start: number;
  new_lines: number;
  lines: DiffLine[];
}

export interface PullRequestFile {
  filename: string;
  previous_filename: string | null;
  status: string;
  additions: number;
  deletions: number;
  changes: number;
  patch: string | null;
  hunks: DiffHunk[];
}

export interface ReviewComment {
  id: number;
  review_session_id: number;
  author: string;
  body: string;
  file_path: string | null;
  line: number | null;
  side: DiffSide;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CommentCreate {
  body: string;
  author?: string;
  file_path?: string | null;
  line?: number | null;
  side?: DiffSide;
}

export interface Finding {
  id: number;
  review_session_id: number;
  pull_request_id: number;
  pull_request_number: number;
  repository_full_name: string;
  title: string;
  description: string | null;
  category: FindingCategory;
  severity: FindingSeverity;
  status: FindingStatus;
  file_path: string | null;
  line_start: number | null;
  line_end: number | null;
  resolved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface FindingCreate {
  title: string;
  description?: string | null;
  category: FindingCategory;
  severity: FindingSeverity;
  file_path?: string | null;
  line_start?: number | null;
  line_end?: number | null;
}

export interface FindingUpdate {
  title?: string;
  description?: string | null;
  category?: FindingCategory;
  severity?: FindingSeverity;
  status?: FindingStatus;
}

export interface FindingFilters {
  repository_id?: number;
  status?: FindingStatus;
  severity?: FindingSeverity;
  category?: FindingCategory;
}

export interface Review {
  id: number;
  pull_request_id: number;
  pull_request_number: number;
  pull_request_title: string;
  repository_full_name: string;
  reviewer: string;
  summary: string | null;
  status: ReviewStatus;
  head_sha: string;
  github_review_id: number | null;
  github_review_url: string | null;
  published_at: string | null;
  completed_at: string | null;
  finding_count: number;
  open_finding_count: number;
  comment_count: number;
  created_at: string;
  updated_at: string;
}

export interface ReviewDetail extends Review {
  comments: ReviewComment[];
  findings: Finding[];
}

export interface ReviewFilters {
  pull_request_id?: number;
  repository_id?: number;
  status?: ReviewStatus;
}

export interface PublishResult {
  review: Review;
  published_comments: number;
}

export interface DashboardSummary {
  repositories: number;
  open_pull_requests: number;
  reviews_in_progress: number;
  reviews_completed: number;
  open_findings: number;
  open_findings_by_severity: Record<FindingSeverity, number>;
  recent_reviews: Review[];
}
