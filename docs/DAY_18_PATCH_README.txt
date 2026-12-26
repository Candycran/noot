NOOT DAY 18: PERFORMANCE, SECURITY AND RECOVERY

1. FIRST, safely commit the untracked Day 16 journal files shown by Git status
   on day-17-quality-assurance. Do not discard them, stash them blindly or use
   git add . to stage private logs or databases. Confirm clean status and merge
   Day 17 to main with git merge --ff-only before branching Day 18.

2. Copy the contents of noot_day18_patch/ to the Noot project root next to
   manage.py. All included files are new; no existing application file is
   intentionally overwritten, no database migrations and no dependencies.

3. Read docs/DAY_18_RELEASE_GATES.md. Run the standalone and Django tests,
   perform the non-destructive SQLite backup and isolated restore, review
   security settings and run the opt-in synthetic 1,000-event benchmark.

4. This package does NOT assert full production readiness. Actual Django
   integration and performance tests require the owner's local environment.
   Previous browser QA failures remain pending independent verification.

Files are UTF-8 LF; Git may print harmless LF/CRLF warnings on Windows.
