#!/usr/bin/env python3
"""Rewrite the merged pull request counts in README.md from the GitHub search API.

Counts merged PRs by bIackr0se in repositories he does not own, leaving out a personal setup repo, benchmark entries
and a hackathon team repo (EXCLUDE). Updates the total and project count in the intro and each "**[Name (N PRs)](.../owner/repo/
pulls...)**" line. Usage: GITHUB_TOKEN=... python3 tools/update_counts.py [--check]
"""
import collections, json, os, re, sys, urllib.request

USER = "bIackr0se"
EXCLUDE = {"ercodex/ByteLogEnv", "lefttosolve2/open-math-agents", "Brcmkrk/START-Zurich-2026"}
README = os.path.join(os.path.dirname(__file__), "..", "README.md")


def search():
    counts, page, seen, total = collections.Counter(), 1, 0, None
    while True:
        q = f"author:{USER}+is:pr+is:merged+-user:{USER}"
        req = urllib.request.Request(f"https://api.github.com/search/issues?q={q}&per_page=100&page={page}",
                                     headers={"Accept": "application/vnd.github+json",
                                              "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"})
        data = json.load(urllib.request.urlopen(req, timeout=30))
        if data.get("incomplete_results"):
            sys.exit("search returned incomplete results; README left unchanged")
        total = data["total_count"] if total is None else total
        seen += len(data["items"])
        for item in data["items"]:
            repo = item["repository_url"].split("/repos/", 1)[1]
            if repo not in EXCLUDE:
                counts[repo] += 1
        if len(data["items"]) < 100:
            if seen != total:
                sys.exit(f"search listed {seen} of {total} results; README left unchanged")
            return counts
        page += 1


def main():
    counts = search()
    total, projects = sum(counts.values()), len(counts)
    lower = {k.lower(): v for k, v in counts.items()}
    text = open(README).read()
    # Only text whose link is this user's own merged-PR search is rewritten, so quoted or unrelated counts stay.
    own = re.escape(f"author%3A{USER}")
    new = re.sub(r"My \[\d+ merged upstream pull requests\](\(https://github\.com/search\?q=" + own +
                 r"[^)]*\) span )\d+ projects",
                 lambda m: f"My [{total} merged upstream pull requests]{m.group(1)}{projects} projects", text, count=1)
    new = re.sub(r"\(\d+ PRs\)\]\(https://github\.com/([^/]+/[^/]+)/pulls(\?[^)]*" + own + r"[^)]*)\)",
                 lambda m: f"({lower.get(m.group(1).lower(), 0)} PRs)](https://github.com/{m.group(1)}/pulls{m.group(2)})",
                 new)
    print(f"{total} merged PRs in {projects} projects")
    if new == text:
        print("README already current")
        return 0
    if "--check" in sys.argv:
        print("README is out of date")
        return 1
    open(README, "w").write(new)
    print("README updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
