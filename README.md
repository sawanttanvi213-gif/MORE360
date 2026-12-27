# MORE360

A decision-support platform that helps a small organization answer three questions: what needs attention, who has time, and which project comes next.

**Status:** working software with synthetic data, version 1.7. MORE has not adopted it, and it has not been deployed to a hosting provider. Every person, project and figure in the demonstration is fictional, and so are the show ideas, field trips and survey. See [BUILD_STATUS.md](BUILD_STATUS.md) for what was tested and what was not.

![The Executive Director's first page](docs/images/view-executive.png)

## Who did what

Tanvi Sawant identified the problem during an internship at MORE, wrote the brief, supplied the artwork, chose the scope and roles, and directed the changes from one version to the next. **Claude, Anthropic's AI model, wrote the code, tests and documents.** The commit messages say the same.

## Four people, four views

The app holds three areas for now: Marketing, MOREtv and Youth. Each account opens on what that person needs.

| Account | Opens on | Money |
|---|---|---|
| Executive Director | All three areas, and the decisions waiting for a yes or no | Every team |
| Marketing Manager | Marketing and MOREtv | Their own team |
| Youth Coordinator | Youth, and the field trip survey | None |
| Media Intern | Their own tasks, with a short menu | None |

| Marketing Manager | Youth Coordinator | Media Intern |
|---|---|---|
| ![Marketing Manager's first page](docs/images/view-marketing.png) | ![Youth Coordinator's first page](docs/images/view-youth.png) | ![Media Intern's first page](docs/images/view-intern.png) |

The views decide what is shown first. The limits on money, participant records and editing are enforced by the server and the database.

## What it does

| Page | In short |
|---|---|
| Overview | What is under way, what needs help, and what waits for a decision |
| My work, Projects, Tasks | One list of projects with a controlled path from proposal to closure, and the tasks behind them |
| People | Planned work against the hours people really have, week by week |
| Money | Budgets, spending and forecasts. Financial return is kept apart from community impact |
| Project ranking | Weighted scoring, comparison, sensitivity, and an optimizer that respects staff, skill and budget limits |
| Try a decision | Test a hire, a delay or a new program on a copy. Real projects change only on approval |
| Ask a question | Answers from the records, with sources. Works without an API key |
| Reports | Ten reports as PDF, Excel and CSV |

![Try a decision](docs/images/scenarios.png)

**Built for seven departments, shown with two.** Real Estate, Community Development, Green Energy, Website & Digital Management, and Administration are marked "Coming soon". Their pages are in the code. `python -m app.cli seed --reset --all-departments` opens them, with a full view, three more accounts and a team of twenty.

## Start on Windows

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and open it once.
2. Right-click the ZIP and choose **Extract All**. Do not run it from inside the ZIP.
3. In the extracted `MORE360` folder, double-click **Start MORE360**. If Windows warns about an unknown publisher, choose More info, then Run anyway.

The first start takes several minutes. The browser opens when it is ready. If something is missing, the window says what. **Stop MORE360** stops it and keeps the data.

## Start with Docker

```
docker compose up --build
```

Run this in the folder that holds `docker-compose.yml`. If port 3000 is taken, set `WEB_PORT` to another number first.

Open http://localhost:3000 and choose a role. The password for every demonstration account is `demo-more360`.

| Account | Role |
|---|---|
| `executive@demo.more360` | Executive Director |
| `manager@demo.more360` | Marketing Manager |
| `coordinator@demo.more360` | Youth Coordinator |
| `employee@demo.more360` | Media Intern |

With `--all-departments` there are three more: `analyst@demo.more360`, `viewer@demo.more360` and `admin@demo.more360`.

## Start without Docker

Needs Python 3.13, Node 22 or later, and PostgreSQL 16 with a user that may create roles.

```
createuser --createrole --pwprompt more360     # password: more360
createdb --owner more360 more360

cp .env.example backend/.env
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
alembic upgrade head
python -m app.cli seed
uvicorn app.main:app --port 8000
```

In a second terminal:

```
cd frontend
npm ci
npm run build
npm start
```

The API documentation is at http://localhost:8000/api/docs. `python -m app.cli seed --reset` rebuilds the demonstration with Marketing, MOREtv and Youth. Add `--all-departments` for every department, which also adds the missing departments to the organization workspace. Nothing in the organization workspace is ever deleted.

## Tests

```
createdb --owner more360 more360_test

cd backend && pip install -r requirements-dev.txt && ruff check . && pytest
cd frontend && npm run typecheck && npm test
cd frontend && npx playwright install chromium && npm run e2e
```

The browser tests need both servers running and rebuild the demonstration workspace.

## How it is built

Next.js, TypeScript, Tailwind CSS, shadcn-style components and Recharts in front. FastAPI, SQLAlchemy, Pandas, SciPy and scikit-learn behind. PostgreSQL with row-level security. One rule holds it together: every number is calculated in one place, so pages, reports and the assistant agree. More in [System Architecture](docs/10-system-architecture.md).

## Look and artwork

Colors are tokens in `frontend/app/globals.css`. The supplied artwork is unchanged in `frontend/public/assets/{brand,illustrations,departments}`. The app shows web versions from `assets/web`, trimmed and with the flat background made transparent. To rebuild them after replacing a picture, run `python -m scripts.prepare_brand_assets` in `backend`.

## Two workspaces

The **demonstration** workspace is synthetic. The **organization** workspace starts empty. The database itself refuses a row that belongs to the other one. Participant records stay refused in the organization workspace until a [privacy and security review](docs/24-security-and-data-protection.md#review-before-real-participant-records) is recorded.

## Documentation

The documents describe the full design with all seven departments and roles.

| Business | Technical | Use and quality |
|---|---|---|
| [Requirements](docs/01-business-requirements.md) | [Architecture](docs/10-system-architecture.md) | [User manual](docs/20-user-manual.md) |
| [Problem statement](docs/02-problem-statement.md) | [Entity relationships](docs/11-entity-relationship-diagram.md) | [Interview demonstration](docs/22-interview-demo-script.md) |
| [Stakeholders](docs/03-stakeholder-analysis.md) | [Data dictionary](docs/12-data-dictionary.md) | [Case study](docs/21-project-case-study.md) |
| [Current process](docs/04-current-state-process.md) | [KPI dictionary](docs/13-kpi-dictionary.md) | [Test plan](docs/17-test-plan.md) |
| [Future process](docs/05-future-state-process.md) | [Analytics](docs/14-analytics-methodology.md) | [Acceptance checklist](docs/18-uat-checklist.md) |
| [Functional](docs/06-functional-requirements.md) and [nonfunctional](docs/07-nonfunctional-requirements.md) requirements | [Optimization](docs/15-optimization-methodology.md) | [Deployment](docs/19-deployment-guide.md) |
| [User stories](docs/08-user-stories.md) and [acceptance criteria](docs/09-acceptance-criteria.md) | [Data lineage](docs/23-data-lineage.md) | [Security and data protection](docs/24-security-and-data-protection.md) |
| [Measuring benefits](docs/26-measuring-benefits.md) | [Webhooks and n8n](docs/25-webhooks-and-n8n.md) | [AI governance](docs/16-ai-governance.md) |

The original plan is in [docs/00-architecture-plan.md](docs/00-architecture-plan.md).

## Reuse

This code is shared to be read. It has no open-source license, so ask before you reuse it. MORE's name, logo and artwork are not offered for reuse.
