"""Standing tests for tools/update_counts.py.

Each case is a failure the Codex companion found on an earlier commit of the updater (11 Dec 2026); the commit
named in each docstring shows where it was found. Run: python3 -m unittest discover -s tests
"""
import io
import json
import os
import runpy
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
USER = "bIackr0se"
INTRO_URL = (f"https://github.com/search?q=author%3A{USER}+is%3Apr+is%3Amerged+-user%3A{USER}"
             "&type=pullrequests")
QUERY = f"/pulls?q=is%3Apr+is%3Amerged+author%3A{USER}"
PYRIT_URL = "https://github.com/microsoft/PyRIT" + QUERY


def intro(prs, projects, url=INTRO_URL):
    return f"My [{prs} merged upstream pull requests]({url}) span {projects} projects."


def repo_line(prs, url=PYRIT_URL):
    return f"- **[PyRIT ({prs} PRs)]({url}).**"


def item(repo, n=1):
    return {"repository_url": f"https://api.github.com/repos/{repo}", "title": f"PR {n}",
            "html_url": f"https://github.com/{repo}/pull/{n}", "closed_at": "2026-12-01T00:00:00Z",
            "pull_request": {"merged_at": "2026-12-01T00:00:00Z"}}


# 3 PyRIT, 2 cantools, 1 other: 6 PRs in 3 projects.
DEFAULT = [item("microsoft/PyRIT", i) for i in range(3)] + [item("cantools/cantools", i) for i in range(2)] + \
          [item("example/third")]


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "tools").mkdir()
        (self.root / "assets").mkdir()
        shutil.copyfile(ROOT / "tools" / "update_counts.py", self.root / "tools" / "update_counts.py")
        self.readme = self.root / "README.md"

    def run_updater(self, readme, pages=None, total=None, args=()):
        """Run the updater on README bytes against fake search pages; return (exit code, README bytes)."""
        pages = pages if pages is not None else [DEFAULT]
        total = total if total is not None else sum(len(p) for p in pages)
        replies = iter(json.dumps({"total_count": total, "incomplete_results": False, "items": p}).encode()
                       for p in pages + [[]])
        self.readme.write_bytes(readme)
        with patch.dict(os.environ, {"GITHUB_TOKEN": "test"}), \
                patch("urllib.request.urlopen", side_effect=lambda *_, **__: io.BytesIO(next(replies))), \
                patch.object(sys, "argv", ["update_counts.py", *args]), redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit) as done:
            runpy.run_path(str(self.root / "tools" / "update_counts.py"), run_name="__main__")
        return done.exception.code, self.readme.read_bytes()

    def assert_refused(self, readme, **kw):
        code, after = self.run_updater(readme, **kw)
        self.assertNotIn(code, (0, None))
        self.assertEqual(after, readme)

    def test_updates_intro_and_repo_counts(self):
        code, after = self.run_updater(f"{intro(91, 12)}\n\n{repo_line(19)}\n".encode())
        self.assertEqual(code, 0)
        self.assertEqual(after.decode(), f"{intro(6, 3)}\n\n{repo_line(3)}\n")

    def test_fenced_readmes_are_refused(self):
        """4000e25, 6844378, b462a10: counts inside fenced code were rewritten."""
        body = f"{intro(91, 12)}\n"
        for fence in [f"~~~\n{body}~~~\n",                               # tilde fence alone
                      f"  ```\n{body}  ```\n",                           # indented fence
                      f"```\n~~~\n{body}```\n",                           # other marker inside a fence
                      f"````\n```\n{body}````\n",                         # shorter marker inside a longer fence
                      f"- item\n  ```\n  {body}- next {intro(22, 5)}\n",  # unclosed fence in a list
                      f"```md\n{body}```\n\n{intro(100, 16)}\n"]:         # fenced example beside the real intro
            with self.subTest(fence=fence[:12]):
                self.assert_refused(fence.encode())

    def test_unusual_line_breaks_are_refused(self):
        """5a34fd0, 6844378: CRLF, bare CR and U+2028 were rewritten or split as line ends."""
        for sep in ["\r\n", "\r", " ", " ", "\x85"]:
            with self.subTest(sep=repr(sep)):
                self.assert_refused(f"# Profile{sep}{sep}{intro(91, 12)}{sep}".encode())

    def test_short_search_page_is_refused(self):
        """4377d76: the API reported 101 results, returned 100, and the updater wrote 100."""
        page = [item("microsoft/PyRIT", i) for i in range(100)]
        self.assert_refused(f"{intro(91, 12)}\n".encode(), pages=[page], total=101)

    def test_unrelated_project_count_is_kept(self):
        """4377d76: "12 projects" in an unrelated sentence became "2 projects"."""
        readme = f"{intro(91, 12)}\n\nThe lab runs 12 projects.\n"
        code, after = self.run_updater(readme.encode())
        self.assertEqual(code, 0)
        self.assertEqual(after.decode(), f"{intro(6, 3)}\n\nThe lab runs 12 projects.\n")

    def test_only_exact_excluded_repos_are_dropped(self):
        """4377d76: a repo with "start" in its name was dropped like the hackathon repo."""
        # Two start-kit PRs, one hackathon PR, one other: dropping the wrong repo gives 2 in 2, not 3 in 2.
        pages = [[item("someone/start-kit", 1), item("someone/start-kit", 2), item("Brcmkrk/START-Zurich-2026"),
                  item("other/upstream")]]
        code, after = self.run_updater(f"{intro(91, 12)}\n".encode(), pages=pages)
        self.assertEqual(code, 0)
        self.assertEqual(after.decode(), f"{intro(3, 2)}\n")
        # The exported list names the exact repositories, so dropping any other one instead is caught too.
        rows = json.loads((self.root / "assets" / "prs.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(r["o"] for r in rows), ["other/upstream", "someone/start-kit", "someone/start-kit"])

    def test_other_authors_counts_are_kept(self):
        """4bfa7de, 4c50c8b, fd10590: counts linked to someone else's search were rewritten."""
        other = INTRO_URL.replace(f"author%3A{USER}+", "author%3Asomeone+")
        team = INTRO_URL.replace(f"author%3A{USER}+", f"author%3A{USER}-team+")
        kept = [f"> {intro(9, 7, other)}", f"> {intro(100, 16, team)}",
                repo_line(37, PYRIT_URL + "-team"), repo_line(37, PYRIT_URL + "&note=x"),
                repo_line(37, PYRIT_URL.replace(f"author%3A{USER}", f"-author%3A{USER}"))]
        # The other links come first, so an updater that matched any author would rewrite them before JR's intro.
        readme = "\n\n".join(kept + [intro(91, 12)]) + "\n"
        code, after = self.run_updater(readme.encode())
        self.assertEqual(code, 0)
        self.assertEqual(after.decode(), "\n\n".join(kept + [intro(6, 3)]) + "\n")

    def test_dot_segment_link_is_kept(self):
        """b462a10: a link through /microsoft/../pulls became 0 PRs."""
        line = repo_line(37, "https://github.com/microsoft/.." + QUERY)
        code, after = self.run_updater(f"{intro(91, 12)}\n\n{line}\n".encode())
        self.assertEqual(code, 0)
        self.assertEqual(after.decode(), f"{intro(6, 3)}\n\n{line}\n")


if __name__ == "__main__":
    unittest.main()
