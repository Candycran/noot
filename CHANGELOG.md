# Changelog

## V1 repository presentation cleanup | 2026-12-28

- Retained the approved dashboard layout improvements: consistent spacing, clearer actions, fewer decorative icons, grouped financial cards and chart/detail refinements.
- Removed the developer-only Stitch design link from the desktop and mobile workspace templates. Production preview routes remain disabled by existing configuration.
- Retained the existing closed-registration policy, with a visible but disabled Create Account action during private preview.
- Replaced the outdated project README, added fictional-data application screenshots and added deployment, security and repository hygiene guidance.
- Kept the Git repository, local SQLite database, private configuration, Windows virtual environment and original design archive in this private, full-workspace replacement ZIP; Git continues to ignore the private files. Removed obsolete patch scaffolding and generated caches.
- No financial calculation, database schema or migration changes were intended by this cleanup.

## V1 owner technical preview | 2026-12-28

- Owner-reported website deployment on PythonAnywhere with protected production configuration, persisted SQLite storage and public registration disabled.
- Automated release scripts and manual acceptance records were added during development.

See `docs/DAY_21_RELEASE_DECISION.md` for outstanding public-release requirements.
