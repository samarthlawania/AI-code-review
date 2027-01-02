import { Fragment, useState, type ReactNode } from "react";
import type {
  DiffLine,
  DiffSide,
  Finding,
  PullRequestFile,
  ReviewComment,
} from "../api/types";
import { formatDate } from "../format";
import { Badge, CategoryBadge, FindingStatusBadge, SeverityBadge } from "./Badge";

export interface LineTarget {
  filePath: string;
  line: number;
  side: DiffSide;
}

interface DiffViewerProps {
  files: PullRequestFile[];
  comments?: ReviewComment[];
  findings?: Finding[];
  /** When set, every diff line gets a button to start a comment or finding. */
  onSelectLine?: (target: LineTarget) => void;
  selectedLine?: LineTarget | null;
  /** Rendered directly below the selected line. */
  lineForm?: ReactNode;
}

const LINE_STYLES: Record<DiffLine["type"], { row: string; marker: string }> = {
  addition: { row: "bg-emerald-50", marker: "+" },
  deletion: { row: "bg-red-50", marker: "-" },
  context: { row: "", marker: " " },
};

const FILE_STATUS_TONES: Record<string, "green" | "red" | "amber" | "blue"> = {
  added: "green",
  removed: "red",
  modified: "amber",
  renamed: "blue",
};

export function fileAnchor(filename: string): string {
  return `file-${filename.replace(/[^A-Za-z0-9_-]/g, "-")}`;
}

function targetOf(filePath: string, line: DiffLine): LineTarget {
  return line.type === "deletion"
    ? { filePath, line: line.old_line!, side: "LEFT" }
    : { filePath, line: line.new_line!, side: "RIGHT" };
}

const sameTarget = (a: LineTarget, b: LineTarget | null | undefined) =>
  !!b && a.filePath === b.filePath && a.line === b.line && a.side === b.side;

export function DiffViewer({
  files,
  comments = [],
  findings = [],
  onSelectLine,
  selectedLine,
  lineForm,
}: DiffViewerProps) {
  return (
    <div className="space-y-4">
      {files.map((file) => (
        <FileDiff
          key={file.filename}
          file={file}
          comments={comments.filter((comment) => comment.file_path === file.filename)}
          findings={findings.filter((finding) => finding.file_path === file.filename)}
          onSelectLine={onSelectLine}
          selectedLine={selectedLine}
          lineForm={lineForm}
        />
      ))}
    </div>
  );
}

function FileDiff({
  file,
  comments,
  findings,
  onSelectLine,
  selectedLine,
  lineForm,
}: { file: PullRequestFile; comments: ReviewComment[]; findings: Finding[] } & Pick<
  DiffViewerProps,
  "onSelectLine" | "selectedLine" | "lineForm"
>) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <section id={fileAnchor(file.filename)} className="card scroll-mt-4 overflow-hidden">
      <header className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-slate-50 px-3 py-2">
        <button
          type="button"
          aria-expanded={!collapsed}
          aria-label={`${collapsed ? "Expand" : "Collapse"} ${file.filename}`}
          className="w-5 text-slate-500 hover:text-slate-900"
          onClick={() => setCollapsed((value) => !value)}
        >
          {collapsed ? "▸" : "▾"}
        </button>
        <h3 className="min-w-0 break-all font-mono text-xs font-semibold text-slate-800">
          {file.previous_filename && (
            <span className="font-normal text-slate-500">{file.previous_filename} → </span>
          )}
          {file.filename}
        </h3>
        <Badge tone={FILE_STATUS_TONES[file.status] ?? "slate"}>{file.status}</Badge>
        <span className="ml-auto font-mono text-xs">
          <span className="text-emerald-700">+{file.additions}</span>{" "}
          <span className="text-red-700">-{file.deletions}</span>
        </span>
      </header>
      {!collapsed &&
        (file.hunks.length === 0 ? (
          <p className="px-4 py-3 text-sm text-slate-500">
            No textual diff available (binary file, rename without changes, or diff too large).
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse font-mono text-xs leading-5">
              <tbody>
                {file.hunks.map((hunk) => (
                  <Fragment key={hunk.header + hunk.old_start}>
                    <tr className="bg-sky-50 text-sky-800">
                      <td colSpan={4} className="px-3 py-0.5">
                        {hunk.header}
                      </td>
                    </tr>
                    {hunk.lines.map((line) => {
                      const target = targetOf(file.filename, line);
                      const style = LINE_STYLES[line.type];
                      const selected = sameTarget(target, selectedLine);
                      const lineComments = comments.filter(
                        (comment) => comment.line === target.line && comment.side === target.side,
                      );
                      const lineFindings =
                        target.side === "RIGHT"
                          ? findings.filter(
                              (finding) =>
                                (finding.line_end ?? finding.line_start) === target.line,
                            )
                          : [];
                      return (
                        <Fragment key={`${target.side}-${target.line}`}>
                          <tr
                            className={`group ${style.row} ${selected ? "outline-2 -outline-offset-2 outline-indigo-500" : ""}`}
                          >
                            <td className="w-10 select-none border-r border-slate-200 px-2 text-right text-slate-400">
                              {line.old_line}
                            </td>
                            <td className="w-10 select-none border-r border-slate-200 px-2 text-right text-slate-400">
                              {line.new_line}
                            </td>
                            <td className="w-6 select-none text-center">
                              {onSelectLine && (
                                <button
                                  type="button"
                                  aria-label={`Annotate ${file.filename} line ${target.line} (${
                                    target.side === "LEFT" ? "old" : "new"
                                  })`}
                                  className="size-4 rounded bg-indigo-600 leading-4 text-white opacity-0 focus:opacity-100 group-hover:opacity-100"
                                  onClick={() => onSelectLine(target)}
                                >
                                  +
                                </button>
                              )}
                            </td>
                            <td className="whitespace-pre pr-4">
                              <span className="select-none text-slate-400">{style.marker} </span>
                              {line.content}
                            </td>
                          </tr>
                          {(lineComments.length > 0 || lineFindings.length > 0 || selected) && (
                            <tr>
                              <td colSpan={4} className="border-y border-slate-200 bg-white p-3 font-sans">
                                <div className="max-w-3xl space-y-2">
                                  {lineFindings.map((finding) => (
                                    <InlineFinding key={finding.id} finding={finding} />
                                  ))}
                                  {lineComments.map((comment) => (
                                    <InlineComment key={comment.id} comment={comment} />
                                  ))}
                                  {selected && lineForm}
                                </div>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      );
                    })}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </section>
  );
}

export function InlineComment({ comment }: { comment: ReviewComment }) {
  return (
    <article className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm">
      <header className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <span className="font-semibold text-slate-700">{comment.author}</span>
        <span>{formatDate(comment.created_at)}</span>
        {comment.published_at ? (
          <Badge tone="green">Published</Badge>
        ) : (
          <Badge tone="amber">Pending</Badge>
        )}
      </header>
      <p className="whitespace-pre-wrap text-slate-800">{comment.body}</p>
    </article>
  );
}

function InlineFinding({ finding }: { finding: Finding }) {
  return (
    <article className="rounded-md border border-amber-200 bg-amber-50/60 px-3 py-2 text-sm">
      <header className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-slate-800">{finding.title}</span>
        <SeverityBadge severity={finding.severity} />
        <CategoryBadge category={finding.category} />
        <FindingStatusBadge status={finding.status} />
      </header>
      {finding.description && (
        <p className="mt-1 whitespace-pre-wrap text-slate-700">{finding.description}</p>
      )}
    </article>
  );
}
