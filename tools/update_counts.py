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
    # Only counts whose link is exactly this user's merged-PR search are rewritten, outside fenced code blocks.
    intro_url = re.escape(f"https://github.com/search?q=author%3A{USER}+is%3Apr+is%3Amerged+-user%3A{USER}"
                          "&type=pullrequests")
    repo_query = re.escape(f"/pulls?q=is%3Apr+is%3Amerged+author%3A{USER}")
    intro = re.compile(r"My \[\d+ merged upstream pull requests\]\(" + intro_url + r"\) span \d+ projects")
    per_repo = re.compile(r"\(\d+ PRs\)\]\(https://github\.com/(?!\.\.?/)([^/?#)]+/(?!\.\.?/)[^/?#)]+)" +
                          repo_query + r"\)")

    def fix_repo(m):
        if m.group(1).split("/")[1] in (".", ".."):
            return m.group(0)
        return (f"({lower.get(m.group(1).lower(), 0)} PRs)](https://github.com/{m.group(1)}"
                f"/pulls?q=is%3Apr+is%3Amerged+author%3A{USER})")

    # CommonMark fences: up to three spaces of indent, three or more ` or ~; the closing fence uses the same
    # character, is at least as long and carries nothing after it.
    parts, buf, fence = [], [], None
    for line in text.splitlines(keepends=True):
        m = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if fence is None and m and not (m.group(1)[0] == "`" and "`" in line[m.end():]):
            parts.append("".join(buf)); buf, fence = [line], m.group(1)
        elif fence is not None:
            buf.append(line)
            c = re.match(r" {0,3}(`{3,}|~{3,})[ \t]*\r?\n?$", line)
            if c and c.group(1)[0] == fence[0] and len(c.group(1)) >= len(fence) and len(buf) > 1:
                parts.append("".join(buf)); buf, fence = [], None
        else:
            buf.append(line)
    if fence is None:
        parts.append("".join(buf))
    else:
        parts.append("".join(buf)); parts.append("")  # an unclosed fence runs to the end and stays unchanged
    intro_done = False
    for k in range(0, len(parts), 2):
        if not intro_done and intro.search(parts[k]):
            parts[k] = intro.sub(lambda m: re.sub(r"\[\d+ ", f"[{total} ",
                                                  re.sub(r"span \d+ ", f"span {projects} ", m.group(0))),
                                 parts[k], count=1)
            intro_done = True
        parts[k] = per_repo.sub(fix_repo, parts[k])
    new = "".join(parts)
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
