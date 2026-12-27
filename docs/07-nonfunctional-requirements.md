# Nonfunctional Requirements

| ID | Requirement | How it is met | Verified |
|---|---|---|---|
| NFR-1 | Permissions hold in the backend and the database | API checks and row-level security | Automated tests |
| NFR-2 | Workspaces are isolated | Composite foreign key and row policy | Automated tests |
| NFR-3 | Passwords and sessions are safe | Argon2, httpOnly cookie, lockout after five failures, request header check | Automated tests |
| NFR-4 | Runs without paid services | Offline assistant, local sign-in | Automated tests run with no key |
| NFR-5 | Works at desktop, tablet and phone widths | Checked at 1440, 1024, 768 and 390 pixels for sideways scrolling | Browser tests |
| NFR-6 | Accessible | WCAG 2.1 A and AA rules that a tool can detect, keyboard focus, reduced motion | axe in browser tests. No screen-reader session has been done |
| NFR-7 | Same input gives the same result | Fixed seeds, tested demo data | Automated tests |
| NFR-8 | Changes are traceable | Append-only audit trail for the application role | Automated tests |
| NFR-9 | Recoverable | Backup and restore procedure | Tried once on the demo database |
| NFR-10 | Portable | Docker Compose, PostgreSQL 16, managed hosting files | Compose tried. Hosted deployment **not** tried |
| NFR-11 | Pages answer in a few seconds at demonstration size | Snapshot loaded once per request | Observed only. **No load test** |

Targets for availability, concurrent users and response time need to be agreed. The design assumes tens of users and hundreds of projects.
