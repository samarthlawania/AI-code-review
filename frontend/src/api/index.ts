import { http } from "./client";
import type {
  CommentCreate,
  DashboardSummary,
  Finding,
  FindingCreate,
  FindingFilters,
  FindingUpdate,
  PublishResult,
  PullRequest,
  PullRequestFile,
  PullRequestState,
  Repository,
  RepositoryCreate,
  RepositorySyncResult,
  RepositoryUpdate,
  Review,
  ReviewComment,
  ReviewDetail,
  ReviewFilters,
  ReviewStatus,
} from "./types";

const get = <T>(url: string, params?: object) =>
  http.get<T>(url, { params }).then((response) => response.data);
const post = <T>(url: string, body?: object) =>
  http.post<T>(url, body).then((response) => response.data);
const patch = <T>(url: string, body: object) =>
  http.patch<T>(url, body).then((response) => response.data);
const remove = (url: string) => http.delete<void>(url).then(() => undefined);

export const api = {
  getDashboard: () => get<DashboardSummary>("/dashboard"),

  listRepositories: () => get<Repository[]>("/repositories", { limit: 200 }),
  getRepository: (id: number) => get<Repository>(`/repositories/${id}`),
  createRepository: (data: RepositoryCreate) => post<Repository>("/repositories", data),
  updateRepository: (id: number, data: RepositoryUpdate) =>
    patch<Repository>(`/repositories/${id}`, data),
  deleteRepository: (id: number) => remove(`/repositories/${id}`),
  syncRepository: (id: number) => post<RepositorySyncResult>(`/repositories/${id}/sync`),

  listPullRequests: (repositoryId: number, state?: PullRequestState) =>
    get<PullRequest[]>(`/repositories/${repositoryId}/pull-requests`, {
      state,
      limit: 200,
    }),
  getPullRequest: (id: number, refresh = false) =>
    get<PullRequest>(`/pull-requests/${id}`, refresh ? { refresh: true } : undefined),
  listPullRequestFiles: (id: number) =>
    get<PullRequestFile[]>(`/pull-requests/${id}/files`),

  createReview: (pullRequestId: number, data: { reviewer: string; summary?: string }) =>
    post<ReviewDetail>(`/pull-requests/${pullRequestId}/reviews`, data),
  listReviews: (filters: ReviewFilters = {}) =>
    get<Review[]>("/reviews", { ...filters, limit: 200 }),
  getReview: (id: number) => get<ReviewDetail>(`/reviews/${id}`),
  updateReview: (id: number, data: { summary?: string | null; status?: ReviewStatus }) =>
    patch<ReviewDetail>(`/reviews/${id}`, data),
  addComment: (reviewId: number, data: CommentCreate) =>
    post<ReviewComment>(`/reviews/${reviewId}/comments`, data),
  publishReview: (id: number) => post<PublishResult>(`/reviews/${id}/publish`),

  createFinding: (reviewId: number, data: FindingCreate) =>
    post<Finding>(`/reviews/${reviewId}/findings`, data),
  listFindings: (filters: FindingFilters = {}) =>
    get<Finding[]>("/findings", { ...filters, limit: 200 }),
  updateFinding: (id: number, data: FindingUpdate) =>
    patch<Finding>(`/findings/${id}`, data),
  deleteFinding: (id: number) => remove(`/findings/${id}`),
};
