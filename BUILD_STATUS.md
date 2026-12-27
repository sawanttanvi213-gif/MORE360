# Build Status

Last verified: 26 December 2026, version 1.8.0. Rows marked 1.1.0 were not repeated.

## Verification results

| Check | Result |
|---|---|
| Backend tests, real PostgreSQL 16 | 93 passed, 0 failed |
| Component tests | 22 passed, 0 failed |
| Browser tests in Chrome, every department | 78 passed, 0 failed |
| Browser tests in Chrome, Marketing, MOREtv and Youth only, all four accounts | 12 passed, 0 failed |
| Python lint, TypeScript check, production build | No errors |
| Browser preview, all four accounts | 221 page views without an error |
| Fresh copy installed from the README (1.1.0) | Worked: clone, install, migrate with a non-superuser database user, seed, build, sign in |
| (1.1.0) Docker Compose from empty, migrate, seed, sign in, pictures and PDF through the web container | Worked. The test machine's own network certificate had to be added to the image files |
| (1.1.0) Every main page at 1440, 1024, 768 and 390 pixels | 92 page views: no broken or stretched picture, no sideways overflow, no console error |
| Windows start and stop files | **Not run on Windows.** Written and read through only |
| (1.1.0) Backup and restore into a second database | Row counts, policies and expense total matched |
| Known vulnerabilities, frontend | 0 (`npm audit`) |
| Known vulnerabilities, backend | 1: Pillow 13.0.0, CVE-2026-137940, no fixed version published yet. It comes with the PDF library. MORE360 never opens an uploaded image |

The browser tests include the full 14-step demonstration, ten reports in three formats, four screen widths, and detectable WCAG 2.1 A and AA rules on every section. The twenty checks required by the brief are mapped in the [test plan](docs/appendix/17-test-plan.md).

> In this public repository, MORE's own show ideas, trip list and survey questions are replaced with samples.

## Changed in 1.8.0

- A project on hold is no longer called On track or counted as under way. It shows On Hold, or Needs attention while it still has overdue tasks, and Overview says what to decide.
- **Try a decision** is in the main menu.
- Three documents are featured: the case study, the KPI dictionary and the analytics method. The rest are in `docs/appendix`.
- `npm run typecheck` works on a fresh copy, without a build first.

## Changed in 1.7.0

- Each of the four accounts has its own view. The Executive Director opens on all three areas, all money and the approvals. The Marketing Manager opens on Marketing and MOREtv, with that team's money. The Youth Coordinator opens on Youth and the field trip survey. The Media Intern opens on their own tasks, with four pages in the menu.
- Projects, Tasks, People, Reports, Results and Ask a question start on the same areas for each person. The Executive Director's Money page starts with all teams together.
- This decides what is shown. The server still enforces money, participant and editing limits, as before. Names and dates of other teams' projects are not secret and can be opened by a direct link.
- A report for one department lists only that department's decisions and issues. Before, it listed everyone's.
- The assistant suggests "Which team has the most work?" in place of a question that assumed Marketing was overbooked.
- The views are in `frontend/lib/focus.ts` and `frontend/lib/nav.ts`. They apply while only Marketing and Youth are open.

## Changed in 1.6.0

- The demonstration is a team of four: Executive Director, Marketing Manager, Youth Coordinator and Media Intern. They are the four sign-in accounts and the whole staff in People, Tasks and Money, and planned work fits their hours.
- The Business Analyst, Read-Only Viewer and System Administrator accounts exist only with `--all-departments`. The roles still exist. Only an administrator can add users, so create one with `python -m app.cli create-user` in the organization workspace.
- The sign-in page shows job titles.

## Changed in 1.5.0

- The original sign-in picture is back.
- The other five departments are named as **Coming soon** on the first page and on Teams. They have no page, projects or figures. The list is in `frontend/lib/focus.ts`.

## Changed in 1.4.0

- The app starts with Marketing, MOREtv and Youth only. Projects, people, money, reports, settings, import types and the assistant hold nothing from the other departments, and the totals are for these areas alone.
- The Simple and Full switch is gone while only these areas are there. The app keeps to the simple view.
- The browser preview asks for its data again on every visit, so an update is not hidden by an older copy in the browser.
- To bring the other departments back: `python -m app.cli seed --reset --all-departments`. It rebuilds the demonstration with all seven and adds the missing ones to the organization workspace. It never deletes organization records.
- An organization workspace created by an earlier version keeps all its departments.

## Changed in 1.3.0

- Marketing uses only the pages MORE runs: LinkedIn, YouTube, Instagram and TikTok. Migration 0005 applies the rule to new records and keeps older rows as they are.
- **MOREtv ideas** in the Marketing workspace: a sample mission and eight sample show ideas. They are fixed text and are not projects yet.
- **Field trips** in the Youth workspace: eight sample trips and survey questions. All answers shown are invented and marked "Sample data". No real answers, names, groups, attendance or registrations are in the app. There is no screen for collecting answers.
- The text of both pages is in `frontend/lib/program-content.ts`.

## Changed in 1.2.0

- A simple view, shown first. Plain page names, one line on what each page is for, fewer columns and figures, and the rest behind **Show more detail** or **More tools**. **Simple** and **Full** at the top switch between the two, and the choice is kept. Both use the same calculations.
- The simple view concentrates on Marketing, MOREtv and Youth. Nothing was deleted. The full view shows every department. The list is in `frontend/lib/focus.ts`. MOREtv is recognized by project names that start with "MOREtv", because it is part of the Marketing department.
- Fixed: the portfolio optimizer page stopped working when no plan fits. It now explains what is short.
- Fixed: demonstration data created on a Saturday or Sunday could not fit its own projects. It now starts on the Friday before.

## Changed in 1.1.0

- MORE colors, logo, favicon, and logo in the sidebar, sign-in page and PDF and Excel reports.
- The 12 supplied pictures: sign-in, overview banner, Scenario Planner, seven department cards, MORE Insights icon.
- Department names match the organization's own. Migration 0004 renames existing workspaces unless someone already changed the name.
- Fixed: rebuilding the demonstration read tasks and hours of the organization workspace too. It could stop on a task without an estimate, or link real hours to tasks. It now reads only its own workspace, with a test.
- Fixed: the Properties tab of Real Estate stopped working for roles that may not see its finances. It now says the information is restricted.
- A read-only browser preview in `frontend/preview`, with recorded demonstration data.
- Report columns with short text no longer break words in PDF.

## Completed

| Phase | Contents |
|---|---|
| Foundation | Schema, four migrations, row-level security, sign-in, roles, design system, navigation, demonstration data |
| Operations | Projects, tasks, milestones, assignments, imports |
| Business intelligence | Overview, finance, performance, capacity, SQL views |
| Decision support | Scoring, sensitivity, optimizer, scenarios, approval |
| Departments | All seven. Youth, Marketing and Real Estate are the deepest |
| Intelligence | Assistant, early warnings, forecast, ten reports, eight automation rules, notifications |
| Verification | Tests, accessibility scan, internal security pass, documents, deployment files |

## Built but not tried live

| Item | What was tested instead |
|---|---|
| Supabase sign-in and hosting | Sign-in with a stand-in for Supabase |
| OpenAI provider | Requests and rejection of invented numbers with a stand-in |
| Webhook and n8n | Nothing was sent to a real receiver |
| Render and Vercel | Images built and run locally only |

## Remaining work

| Work | Needs |
|---|---|
| Validate requirements, process maps, weights and roles | Stakeholders at MORE |
| User acceptance testing | Real users, [checklist](docs/appendix/18-uat-checklist.md) |
| Privacy and security review, penetration test | A qualified reviewer |
| Load test, screen-reader test, Safari and Firefox | Time and a hosted copy |

## Known limitations

- Documents and task attachments are links. There is no file upload.
- KPI observations are entered or imported, not refreshed from operations.
- The project delay model is not built, only its data check. The task delay model is off in the demonstration because it does not beat the average.
- Past dashboards are rebuilt from dates, so past pauses do not show.
- Built-in accounts have no password reset by email. An administrator sets a new password.
- No multi-factor sign-in, and no request limit per network address.
- The optimizer ignores skill level and assumes work can move between people with the same skill.
- The portfolio is loaded on every analytical request. This suits hundreds of projects, not tens of thousands.

## Assumptions

| Assumption | Where to change it |
|---|---|
| Weights and recommendation thresholds | Strategic Prioritization, Settings |
| 80% of hours can be planned, 13-week horizon | Settings |
| Alerts at 14 days without update and 85% of budget | Settings |
| Retention of 1,095 days for participants and 2,555 for the audit trail | Settings |
| Amounts are in US dollars | Code, `frontend/lib/format.ts` and backend text |
| Project names and status are visible to every signed-in role | Row policies |
