import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { toApiError } from "../api/client";
import type { Repository } from "../api/types";
import { Badge } from "../components/Badge";
import { AsyncView, EmptyState, ErrorAlert, Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { formatDate } from "../format";
import { useAsync } from "../hooks/useAsync";

const FULL_NAME_PATTERN = /^[A-Za-z0-9-]+\/[A-Za-z0-9._-]+$/;

function ConnectRepositoryForm({ onConnected }: { onConnected: () => void }) {
  const [fullName, setFullName] = useState("");
  const [installationId, setInstallationId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setNotice(null);
    if (!FULL_NAME_PATTERN.test(fullName.trim())) {
      setError("Enter the repository as owner/name, for example octocat/Hello-World.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const repository = await api.createRepository({
        full_name: fullName.trim(),
        installation_id: installationId ? Number(installationId) : null,
      });
      setFullName("");
      setInstallationId("");
      try {
        const result = await api.syncRepository(repository.id);
        setNotice(
          `Connected ${repository.full_name} and synchronized ${result.pull_requests_synced} pull requests.`,
        );
      } catch (cause) {
        setError(
          `Connected ${repository.full_name}, but synchronizing with GitHub failed: ${toApiError(cause).message}`,
        );
      }
      onConnected();
    } catch (cause) {
      setError(toApiError(cause).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="card mb-6 space-y-3 p-4" aria-label="Connect repository">
      <h2 className="text-sm font-semibold text-slate-900">Connect a repository</h2>
      {error && <ErrorAlert message={error} />}
      {notice && <Notice>{notice}</Notice>}
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-56 flex-1">
          <label className="label" htmlFor="repository-full-name">
            Repository
          </label>
          <input
            id="repository-full-name"
            className="input"
            placeholder="owner/name"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
          />
        </div>
        <div className="w-48">
          <label className="label" htmlFor="repository-installation-id">
            Installation ID (optional)
          </label>
          <input
            id="repository-installation-id"
            className="input"
            inputMode="numeric"
            pattern="[0-9]*"
            placeholder="GitHub App installation"
            value={installationId}
            onChange={(event) => setInstallationId(event.target.value.replace(/\D/g, ""))}
          />
        </div>
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Connecting…" : "Connect"}
        </button>
      </div>
    </form>
  );
}

function RepositoryRow({ repository }: { repository: Repository }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
      <div className="min-w-0">
        <Link
          to={`/repositories/${repository.id}`}
          className="font-medium text-indigo-600 hover:underline"
        >
          {repository.full_name}
        </Link>
        {repository.description && (
          <p className="truncate text-sm text-slate-500">{repository.description}</p>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <Badge>{repository.default_branch}</Badge>
        {repository.is_private && <Badge tone="amber">Private</Badge>}
        {!repository.is_active && <Badge tone="red">Inactive</Badge>}
        <span>Synced: {formatDate(repository.last_synced_at)}</span>
      </div>
    </li>
  );
}

export function RepositoriesPage() {
  const repositories = useAsync(api.listRepositories, []);

  return (
    <>
      <PageHeader
        title="Repositories"
        subtitle="GitHub repositories connected to the review platform."
      />
      <ConnectRepositoryForm onConnected={repositories.reload} />
      <AsyncView state={repositories}>
        {(items) =>
          items.length === 0 ? (
            <EmptyState title="No repositories connected">
              Connect a repository above to start reviewing its pull requests.
            </EmptyState>
          ) : (
            <ul className="card divide-y divide-slate-100" aria-label="Connected repositories">
              {items.map((repository) => (
                <RepositoryRow key={repository.id} repository={repository} />
              ))}
            </ul>
          )
        }
      </AsyncView>
    </>
  );
}
