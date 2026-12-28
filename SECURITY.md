# Security and responsible disclosure

Noot processes sensitive financial records. Its publicly visible source is not a statement that the hosted service is ready to accept public users.

## Current scope

- The public website is an owner-operated private technical preview; new account registration remains closed.
- Use fictional data for demonstration and testing. Do not upload actual bank, wallet or financial statements.
- Never commit credentials, `.env`, production configuration secrets, SQLite databases, backups, access tokens or personal financial records. The owner-only full-workspace ZIP includes local private files; do not share it publicly. Git ignore rules do not erase information already committed in history.
- Do not rely on the current single-worker SQLite configuration for unrestricted production use.

## Reporting a vulnerability

Please contact the repository owner privately through GitHub rather than publishing exploit details, passwords or personal data in an issue. If GitHub private vulnerability reporting becomes available for this repository, use it. Do not submit live financial records or proof-of-concept attacks against other users.

## Before enabling public registration

Perform a hosted assessment of access controls, session and cookie settings, password recovery, SMTP delivery, user isolation, input validation, deployment permissions and logs. Demonstrate off-host encrypted backups and isolated restoration, and confirm the database and hosting can handle the expected concurrency. Record approval before changing `NOOT_ALLOW_REGISTRATION`.

This document provides operational guidance, not a security certification.
