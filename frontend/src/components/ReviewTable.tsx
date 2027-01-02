import { Link } from "react-router-dom";
import type { Review } from "../api/types";
import { formatDate } from "../format";
import { Badge, ReviewStatusBadge } from "./Badge";

export function ReviewTable({ reviews }: { reviews: Review[] }) {
  return (
    <div className="card overflow-x-auto">
      <table className="w-full">
        <thead className="border-b border-slate-200 bg-slate-50">
          <tr>
            <th className="th">Review</th>
            <th className="th">Pull request</th>
            <th className="th">Reviewer</th>
            <th className="th">Status</th>
            <th className="th">Findings</th>
            <th className="th">Comments</th>
            <th className="th">Started</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {reviews.map((review) => (
            <tr key={review.id} className="hover:bg-slate-50">
              <td className="td">
                <Link
                  to={`/reviews/${review.id}`}
                  className="font-medium text-indigo-600 hover:underline"
                >
                  Review #{review.id}
                </Link>
              </td>
              <td className="td">
                <Link to={`/pull-requests/${review.pull_request_id}`} className="hover:underline">
                  <span className="text-slate-500">
                    {review.repository_full_name}#{review.pull_request_number}
                  </span>{" "}
                  {review.pull_request_title}
                </Link>
              </td>
              <td className="td">{review.reviewer}</td>
              <td className="td">
                <span className="flex flex-wrap gap-1">
                  <ReviewStatusBadge status={review.status} />
                  {review.published_at && <Badge tone="purple">Published</Badge>}
                </span>
              </td>
              <td className="td">
                {review.finding_count}
                {review.open_finding_count > 0 && (
                  <span className="text-amber-700"> ({review.open_finding_count} open)</span>
                )}
              </td>
              <td className="td">{review.comment_count}</td>
              <td className="td whitespace-nowrap text-slate-500">
                {formatDate(review.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
