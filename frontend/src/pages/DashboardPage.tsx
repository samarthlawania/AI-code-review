import { Link } from "react-router-dom";
import { api } from "../api";
import { FINDING_SEVERITIES } from "../api/types";
import { SeverityBadge } from "../components/Badge";
import { AsyncView, EmptyState } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { ReviewTable } from "../components/ReviewTable";
import { useAsync } from "../hooks/useAsync";

function StatCard({ label, value, to }: { label: string; value: number; to: string }) {
  return (
    <Link to={to} className="card block p-4 transition hover:border-indigo-300">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
    </Link>
  );
}

export function DashboardPage() {
  const summary = useAsync(api.getDashboard, []);

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Manual code review activity at a glance." />
      <AsyncView state={summary}>
        {(data) => (
          <div className="space-y-8">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
              <StatCard label="Repositories" value={data.repositories} to="/repositories" />
              <StatCard label="Open pull requests" value={data.open_pull_requests} to="/repositories" />
              <StatCard label="Reviews in progress" value={data.reviews_in_progress} to="/reviews" />
              <StatCard label="Completed reviews" value={data.reviews_completed} to="/reviews" />
              <StatCard label="Open findings" value={data.open_findings} to="/findings" />
            </div>

            <section>
              <h2 className="mb-3 text-sm font-semibold text-slate-900">Open findings by severity</h2>
              <div className="card flex flex-wrap gap-6 p-4">
                {FINDING_SEVERITIES.map((severity) => (
                  <div key={severity} className="flex items-center gap-2">
                    <SeverityBadge severity={severity} />
                    <span className="text-sm font-semibold">
                      {data.open_findings_by_severity[severity] ?? 0}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section>
              <h2 className="mb-3 text-sm font-semibold text-slate-900">Recent reviews</h2>
              {data.recent_reviews.length === 0 ? (
                <EmptyState title="No reviews yet">
                  <Link to="/repositories" className="text-indigo-600 hover:underline">
                    Connect a repository
                  </Link>{" "}
                  and start a review from one of its pull requests.
                </EmptyState>
              ) : (
                <ReviewTable reviews={data.recent_reviews} />
              )}
            </section>
          </div>
        )}
      </AsyncView>
    </>
  );
}
