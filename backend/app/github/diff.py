"""Parse the unified-diff `patch` GitHub returns for a changed file."""

import re
from dataclasses import dataclass, field
from typing import Literal

_HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

LineType = Literal["context", "addition", "deletion"]


@dataclass(frozen=True)
class DiffLine:
    type: LineType
    content: str
    old_line: int | None
    new_line: int | None


@dataclass
class DiffHunk:
    header: str
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    lines: list[DiffLine] = field(default_factory=list)


def parse_patch(patch: str | None) -> list[DiffHunk]:
    """Split a patch into hunks with old/new line numbers for every line.

    Binary and oversized files have no patch; they yield no hunks.
    """
    if not patch:
        return []
    hunks: list[DiffHunk] = []
    old_line = new_line = 0
    for raw in patch.split("\n"):
        match = _HUNK_HEADER.match(raw)
        if match:
            old_start, old_count, new_start, new_count = match.groups()
            old_line, new_line = int(old_start), int(new_start)
            hunks.append(
                DiffHunk(
                    header=raw,
                    old_start=old_line,
                    old_lines=int(old_count) if old_count is not None else 1,
                    new_start=new_line,
                    new_lines=int(new_count) if new_count is not None else 1,
                )
            )
            continue
        if not hunks or raw.startswith("\\"):  # "\ No newline at end of file"
            continue
        marker, content = raw[:1], raw[1:]
        if marker == "+":
            hunks[-1].lines.append(DiffLine("addition", content, None, new_line))
            new_line += 1
        elif marker == "-":
            hunks[-1].lines.append(DiffLine("deletion", content, old_line, None))
            old_line += 1
        else:
            hunks[-1].lines.append(DiffLine("context", content, old_line, new_line))
            old_line += 1
            new_line += 1
    return hunks
