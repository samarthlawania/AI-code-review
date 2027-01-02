import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { toApiError } from "../api/client";
import type { PullRequest, PullRequestState, Repository } from "../api/types";
import { Badge, PullRequestStateBadge } from "../components/Badge";
import { AsyncView, EmptyState, ErrorAlert, Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { formatDate, humanize } from "../format";
import { useAsync } from "../hooks/useAsync";

const STATE_FILTERS: (PullRequestState | "all")[] = ["all", "open", "merged", "closed"];

function PullRequestList({ pullRequests }: { pullRequests: PullRequest[] }) {
  if (pullRequests.length === 0) {
    return (
      <EmptyState title="No pull requests">
        Synchronize with GitHub to import this repository's pull requests.
      </EmptyState>
    );
  }
  return (
    <ul className="card divide-y divide-slate-100" aria-label="Pull requests">
      {pullRequests.map((pullRequest) => (
        <li key={pullRequest.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="min-w-0">
            <Link
              to={`/pull-requests/${pullRequest.id}`}
              className="font-medium text-slate-900 hover:text-indigo-600 hover:underline"
            >
              {pullRequest.title}
            </Link>
            <p className="text-xs text-slate-500">
              #{pullRequest.number} by {pullRequest.author_login ?? "unknown"} ·{" "}
              <span className="font-mono">
                {pullRequest.head_ref} → {pullRequest.base_ref}
              </span>{" "}
              · updated {formatDate(pullRequest.github_updated_at)}
            </p>
          </div>
          <div className="flex gap-2">
            {pullRequest.is_draft && <Badge>Draft</Badge>}
            <PullRequestStateBadge state={pullRequest.state} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function RepositoryFacts({ repository }: { repository: Repository }) {
  const facts: [string, React.ReactNode][] = [
    ["Default branch", <span className="font-mono">{repository.default_branch}</span>],
    ["Visibility", repository.is_private ? "Private" : "Public"],
    ["Status", repository.is_active ? "Active" : "Inactive"],
    ["GitHub App installation", repository.installation_id ?? "Not linked"],
    ["Last synchronized", formatDate(repository.last_synced_at)],
    ["Connected", formatDate(repository.created_at)],
  ];
  return (
    <dl className="card mb-6 grid grid-cols-2 gap-4 p-4 lg:grid-cols-6">
      {facts.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs font-medium text-slate-500">{label}</dt>
          <dd className="mt-0.5 text-sm text-slate-900">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function RepositoryDetailPage() {
  const repositoryId = Number(useParams().repositoryId);
  const navigate = useNavigate();
  const [stateFilter, setStateFilter] = useState<PullRequestState | "all">("all");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const repository = useAsync(() => api.getRepository(repositoryId), [repositoryId]);
  const pullRequests = useAsync(
    () => api.listPullRequests(repositoryId, stateFilter === "all" ? undefined : stateFilter),
    [repositoryId, stateFilter],
  );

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

  const sync = () =>
    run(async () => {
      const result = await api.syncRepository(repositoryId);
      repository.setData(result.repository);
      pullRequests.reload();
      setNotice(`Synchronized ${result.pull_requests_synced} pull requests from GitHub.`);
    });

  const toggleActive = (current: Repository) =>
    run(async () => {
      repository.setData(
        await api.updateRepository(repositoryId, { is_active: !current.is_active }),
      );
    });

  const disconnect = (current: Repository) => {
    const confirmed = window.confirm(
      `Disconnect ${current.full_name}? Its pull requests, reviews and findings will be deleted.`,
    );
    if (!confirmed) return;
    void run(async () => {
      await api.deleteRepository(repositoryId);
      navigate("/repositories");
    });
  };

  return (
    <AsyncView state={repository}>
      {(data) => (
        <>
          <PageHeader
            crumbs={[{ label: "Repositories", to: "/repositories" }, { label: data.full_name }]}
            title={data.full_name}
            subtitle={data.description}
            actions={
              <>
                <a className="btn" href={data.html_url} target="_blank" rel="noreferrer">
                  Open on GitHub
                </a>
                <button type="button" className="btn" disabled={busy} onClick={() => toggleActive(data)}>
                  {data.is_active ? "Deactivate" : "Activate"}
                </button>
                <button type="button" className="btn btn-danger" disabled={busy} onClick={() => disconnect(data)}>
                  Disconnect
                </button>
                <button type="button" className="btn btn-primary" disabled={busy} onClick={sync}>
                  {busy ? "Working…" : "Sync from GitHub"}
                </button>
              </>
            }
          />
          <div className="mb-4 space-y-2">
            {error && <ErrorAlert message={error} />}
            {notice && <Notice>{notice}</Notice>}
          </div>
          <RepositoryFacts repository={data} />

          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-slate-900">Pull requests</h2>
            <div className="flex gap-1" role="group" aria-label="Filter by state">
              {STATE_FILTERS.map((state) => (
                <button
                  key={state}
                  type="button"
                  aria-pressed={stateFilter === state}
                  className={`btn px-2.5 py-1 text-xs ${stateFilter === state ? "btn-primary" : ""}`}
                  onClick={() => setStateFilter(state)}
                >
                  {humanize(state)}
                </button>
              ))}
            </div>
          </div>
          <AsyncView state={pullRequests}>
            {(items) => <PullRequestList pullRequests={items} />}
          </AsyncView>
        </>
      )}
    </AsyncView>
  );
}
