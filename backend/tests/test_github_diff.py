from app.github.diff import parse_patch
from tests.fakes import SAMPLE_PATCH


def test_parse_patch_numbers_every_line() -> None:
    (hunk,) = parse_patch(SAMPLE_PATCH)

    assert (hunk.old_start, hunk.old_lines, hunk.new_start, hunk.new_lines) == (1, 3, 1, 4)
    assert [(line.type, line.old_line, line.new_line, line.content) for line in hunk.lines] == [
        ("context", 1, 1, "import os"),
        ("deletion", 2, None, "CACHE = {}"),
        ("addition", None, 2, "CACHE: dict[str, str] = {}"),
        ("addition", None, 3, "LIMIT = 100"),
        ("context", 3, 4, ""),
    ]


def test_parse_patch_handles_multiple_hunks_and_implicit_counts() -> None:
    patch = "@@ -1 +1 @@ def main():\n-old\n+new\n@@ -40,2 +40,3 @@\n keep\n+added\n keep too"

    first, second = parse_patch(patch)

    assert (first.old_lines, first.new_lines) == (1, 1)
    assert first.header == "@@ -1 +1 @@ def main():"
    assert [line.new_line for line in second.lines] == [40, 41, 42]
    assert [line.old_line for line in second.lines] == [40, None, 41]


def test_parse_patch_without_patch_returns_no_hunks() -> None:
    assert parse_patch(None) == []
    assert parse_patch("") == []
