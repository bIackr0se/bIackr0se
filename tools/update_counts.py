#!/usr/bin/env python3
"""Rewrite the merged pull request counts in README.md from the GitHub search API, and write the same pull
requests to assets/prs.json, which the story page on biackr0se.github.io reads at build time.

Counts merged PRs by bIackr0se in repositories he does not own, leaving out a personal setup repo, benchmark entries
and a hackathon team repo (EXCLUDE). Updates the total and project count in the intro and each "**[Name (N PRs)](.../owner/repo/
pulls...)**" line. Usage: GITHUB_TOKEN=... python3 tools/update_counts.py [--check]
"""
import collections, json, os, re, sys, urllib.request

USER = "bIackr0se"
EXCLUDE = {"ercodex/ByteLogEnv", "lefttosolve2/open-math-agents", "Brcmkrk/START-Zurich-2026"}
README = os.path.join(os.path.dirname(__file__), "..", "README.md")
PRS = os.path.join(os.path.dirname(__file__), "..", "assets", "prs.json")


def search():
    counts, rows, page, seen, total = collections.Counter(), [], 1, 0, None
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
                merged = (item.get("pull_request") or {}).get("merged_at") or item["closed_at"]
                rows.append({"t": item["title"], "r": repo.split("/")[1], "o": repo, "d": merged[:10],
                             "u": item["html_url"]})
        if len(data["items"]) < 100:
            if seen != total:
                sys.exit(f"search listed {seen} of {total} results; README left unchanged")
            return counts, sorted(rows, key=lambda r: (r["d"], r["u"]))
        page += 1


def main():
    counts, rows = search()
    prs_json = json.dumps(rows, ensure_ascii=False, indent=0) + "\n"
    old_json = ""
    if os.path.exists(PRS):
        with open(PRS, encoding="utf-8") as f:
            old_json = f.read()
    total, projects = sum(counts.values()), len(counts)
    lower = {k.lower(): v for k, v in counts.items()}
    with open(README, encoding="utf-8", newline="") as f:
        text = f.read()
    # Only counts whose link is exactly this user's merged-PR search are rewritten.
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

    # This README has no code blocks. Rather than parse Markdown, refuse one that has a fence marker anywhere or
    # a line break other than "\n", so no count inside example code can be rewritten by mistake.
    if re.search(r"```|~~~", text) or any(ch in text for ch in "\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
        sys.exit("README has a code fence or an unusual line break; counts left unchanged")
    new = intro.sub(lambda m: re.sub(r"\[\d+ ", f"[{total} ", re.sub(r"span \d+ ", f"span {projects} ", m.group(0))),
                    text, count=1)
    new = per_repo.sub(fix_repo, new)
    print(f"{total} merged PRs in {projects} projects")
    if new == text and prs_json == old_json:
        print("README and assets/prs.json already current")
        return 0
    if "--check" in sys.argv:
        print("README or assets/prs.json is out of date")
        return 1
    if new != text:
        with open(README, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print("README updated")
    if prs_json != old_json:
        with open(PRS, "w", encoding="utf-8") as f:
            f.write(prs_json)
        print(f"assets/prs.json updated ({len(rows)} pull requests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
