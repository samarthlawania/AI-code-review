import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { toApiError } from "../api/client";
import {
  FINDING_CATEGORIES,
  FINDING_SEVERITIES,
  FINDING_STATUSES,
  type Finding,
  type FindingFilters,
  type FindingStatus,
} from "../api/types";
import { CategoryBadge, FindingStatusBadge, SeverityBadge } from "../components/Badge";
import { AsyncView, EmptyState, ErrorAlert } from "../components/Feedback";
import { FindingActions, FindingLocation } from "../components/FindingCard";
import { PageHeader } from "../components/PageHeader";
import { formatDate, humanize } from "../format";
import { useAsync } from "../hooks/useAsync";

function FilterSelect<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T | undefined;
  options: readonly T[];
  onChange: (value: T | undefined) => void;
}) {
  return (
    <select
      aria-label={`Filter by ${label}`}
      className="input w-40"
      value={value ?? ""}
      onChange={(event) => onChange((event.target.value || undefined) as T | undefined)}
    >
      <option value="">All {label}</option>
      {options.map((option) => (
        <option key={option} value={option}>
          {humanize(option)}
        </option>
      ))}
    </select>
  );
}

export function FindingsPage() {
  const [filters, setFilters] = useState<FindingFilters>({ status: "open" });
  const [error, setError] = useState<string | null>(null);
  const [pendingId, setPendingId] = useState<number | null>(null);
  const findings = useAsync(
    () => api.listFindings(filters),
    [filters.status, filters.severity, filters.category],
  );

  async function changeStatus(finding: Finding, status: FindingStatus) {
    setPendingId(finding.id);
    setError(null);
    try {
      await api.updateFinding(finding.id, { status });
      findings.reload();
    } catch (cause) {
      setError(toApiError(cause).message);
    } finally {
      setPendingId(null);
    }
  }

  return (
    <>
      <PageHeader
        title="Findings"
        subtitle="Issues recorded by reviewers across all repositories."
        actions={
          <>
            <FilterSelect
              label="statuses"
              value={filters.status}
              options={FINDING_STATUSES}
              onChange={(status) => setFilters((current) => ({ ...current, status }))}
            />
            <FilterSelect
              label="severities"
              value={filters.severity}
              options={FINDING_SEVERITIES}
              onChange={(severity) => setFilters((current) => ({ ...current, severity }))}
            />
            <FilterSelect
              label="categories"
              value={filters.category}
              options={FINDING_CATEGORIES}
              onChange={(category) => setFilters((current) => ({ ...current, category }))}
            />
          </>
        }
      />
      {error && (
        <div className="mb-4">
          <ErrorAlert message={error} />
        </div>
      )}
      <AsyncView state={findings}>
        {(items) =>
          items.length === 0 ? (
            <EmptyState title="No findings match these filters" />
          ) : (
            <div className="card overflow-x-auto">
              <table className="w-full">
                <thead className="border-b border-slate-200 bg-slate-50">
                  <tr>
                    <th className="th">Finding</th>
                    <th className="th">Severity</th>
                    <th className="th">Category</th>
                    <th className="th">Status</th>
                    <th className="th">Pull request</th>
                    <th className="th">Created</th>
                    <th className="th">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((finding) => (
                    <tr key={finding.id} className="align-top hover:bg-slate-50">
                      <td className="td">
                        <Link
                          to={`/reviews/${finding.review_session_id}`}
                          className="font-medium text-indigo-600 hover:underline"
                        >
                          {finding.title}
                        </Link>
                        <div>
                          <FindingLocation finding={finding} />
                        </div>
                      </td>
                      <td className="td">
                        <SeverityBadge severity={finding.severity} />
                      </td>
                      <td className="td">
                        <CategoryBadge category={finding.category} />
                      </td>
                      <td className="td">
                        <FindingStatusBadge status={finding.status} />
                      </td>
                      <td className="td">
                        <Link to={`/pull-requests/${finding.pull_request_id}`} className="hover:underline">
                          {finding.repository_full_name}#{finding.pull_request_number}
                        </Link>
                      </td>
                      <td className="td whitespace-nowrap text-slate-500">
                        {formatDate(finding.created_at)}
                      </td>
                      <td className="td">
                        <FindingActions
                          finding={finding}
                          disabled={pendingId === finding.id}
                          onStatusChange={changeStatus}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        }
      </AsyncView>
    </>
  );
}
