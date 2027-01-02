import type {
  Finding,
  PullRequest,
  PullRequestFile,
  Repository,
  ReviewComment,
  ReviewDetail,
} from "../api/types";

const NOW = "2026-12-01T10:00:00Z";

export const repository: Repository = {
  id: 1,
  github_repo_id: 555,
  installation_id: 42,
  name: "widgets",
  full_name: "acme/widgets",
  html_url: "https://github.com/acme/widgets",
  description: "Widget factory",
  default_branch: "main",
  is_private: false,
  is_active: true,
  last_synced_at: NOW,
  created_at: NOW,
  updated_at: NOW,
};

export const pullRequest: PullRequest = {
  id: 10,
  repository_id: 1,
  repository_full_name: "acme/widgets",
  number: 7,
  title: "Add widget cache",
  body: null,
  state: "open",
  is_draft: false,
  author_login: "octocat",
  html_url: "https://github.com/acme/widgets/pull/7",
  head_ref: "feature/cache",
  head_sha: "a".repeat(40),
  base_ref: "main",
  additions: 2,
  deletions: 1,
  changed_files: 1,
  github_created_at: NOW,
  github_updated_at: NOW,
  merged_at: null,
  closed_at: null,
  created_at: NOW,
  updated_at: NOW,
};

export const file: PullRequestFile = {
  filename: "src/cache.py",
  previous_filename: null,
  status: "modified",
  additions: 2,
  deletions: 1,
  changes: 3,
  patch: "",
  hunks: [
    {
      header: "@@ -1,3 +1,4 @@",
      old_start: 1,
      old_lines: 3,
      new_start: 1,
      new_lines: 4,
      lines: [
        { type: "context", content: "import os", old_line: 1, new_line: 1 },
        { type: "deletion", content: "CACHE = {}", old_line: 2, new_line: null },
        { type: "addition", content: "CACHE: dict = {}", old_line: null, new_line: 2 },
        { type: "addition", content: "LIMIT = 100", old_line: null, new_line: 3 },
      ],
    },
  ],
};

export const binaryFile: PullRequestFile = {
  filename: "logo.png",
  previous_filename: null,
  status: "added",
  additions: 0,
  deletions: 0,
  changes: 0,
  patch: null,
  hunks: [],
};

export function makeComment(overrides: Partial<ReviewComment> = {}): ReviewComment {
  return {
    id: 100,
    review_session_id: 20,
    author: "alice",
    body: "Consider an LRU here.",
    file_path: "src/cache.py",
    line: 3,
    side: "RIGHT",
    published_at: null,
    created_at: NOW,
    updated_at: NOW,
    ...overrides,
  };
}

export function makeFinding(overrides: Partial<Finding> = {}): Finding {
  return {
    id: 200,
    review_session_id: 20,
    pull_request_id: 10,
    pull_request_number: 7,
    repository_full_name: "acme/widgets",
    title: "Unbounded cache growth",
    description: "The cache never evicts entries.",
    category: "performance",
    severity: "high",
    status: "open",
    file_path: "src/cache.py",
    line_start: 2,
    line_end: null,
    resolved_at: null,
    created_at: NOW,
    updated_at: NOW,
    ...overrides,
  };
}

export function makeReview(overrides: Partial<ReviewDetail> = {}): ReviewDetail {
  return {
    id: 20,
    pull_request_id: 10,
    pull_request_number: 7,
    pull_request_title: "Add widget cache",
    repository_full_name: "acme/widgets",
    reviewer: "alice",
    summary: null,
    status: "in_progress",
    head_sha: "a".repeat(40),
    github_review_id: null,
    github_review_url: null,
    published_at: null,
    completed_at: null,
    finding_count: 0,
    open_finding_count: 0,
    comment_count: 0,
    created_at: NOW,
    updated_at: NOW,
    comments: [],
    findings: [],
    ...overrides,
  };
}
