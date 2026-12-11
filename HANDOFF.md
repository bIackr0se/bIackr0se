# bIackr0se profile

## Goal
`tools/update_counts.py` keeps the merged pull request counts in this repository's own README.md current; the daily
workflow `.github/workflows/update-counts.yml` runs it and commits a change. Its only input is this README, written by
the repository owner. It rewrites the intro sentence linked to the owner's exact merged-PR search and each project
line linked to that project's exact merged-PR search. The README has no code blocks, and the updater refuses to run (exit 1, README unchanged) on one that
contains a fence marker or a line break other than "\n". Other README layouts,
hand-crafted or hostile Markdown, and links that are not the two exact search URLs are out of scope.
