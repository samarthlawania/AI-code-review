import type { PullRequestFile } from "../api/types";
import { fileAnchor } from "./DiffViewer";

export function FileList({ files }: { files: PullRequestFile[] }) {
  return (
    <nav aria-label="Changed files" className="card">
      <h2 className="border-b border-slate-200 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
        Changed files ({files.length})
      </h2>
      <ul className="max-h-96 overflow-y-auto py-1">
        {files.map((file) => (
          <li key={file.filename}>
            <a
              href={`#${fileAnchor(file.filename)}`}
              className="flex items-center justify-between gap-2 px-3 py-1 text-xs hover:bg-slate-50"
            >
              <span className="truncate font-mono text-slate-700" title={file.filename}>
                {file.filename}
              </span>
              <span className="shrink-0 font-mono">
                <span className="text-emerald-700">+{file.additions}</span>{" "}
                <span className="text-red-700">-{file.deletions}</span>
              </span>
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
