# Deployment Guide

Local use with Docker has been tried. **The hosted steps below have not been carried out.** They follow each provider's documented settings, so check them as you go. Look up current plans and prices yourself.

## Local with Docker

```
docker compose up --build
```

Open http://localhost:3000. Set `WEB_PORT` to use another port. The first start creates the tables and the demonstration workspace. `docker compose down` stops it. Adding `-v` also **deletes the database**.

For local use without Docker, see the [README](../../README.md).

## Settings

All settings are environment variables, listed with comments in [.env.example](../../.env.example).

| Variable | Production value |
|---|---|
| `APP_ENV` | `production`. Turns on secure cookies, hides the API documentation and refuses a default secret |
| `DATABASE_URL` | From the database provider |
| `JWT_SECRET` | At least 32 random characters, for built-in sign-in |
| `DEMO_LOGIN_ENABLED` | `false` |
| `AUTH_PROVIDER` | `local` or `supabase` |
| `BACKEND_URL` | Address of the API. Read when the web app is **built** |

Keep secrets in the provider's secret store, never in the repository.

## 1. Database

PostgreSQL 16, managed, with backups. The user that runs migrations must be allowed to create a role, because migrations create the restricted `more360_app` role.

On Supabase, use the session-mode or direct connection string. Transaction-mode pooling is not suitable for prepared statements. The API uses its own connection and does not use Supabase's automatic REST API. In Supabase, turn off the Data API, or make sure the `public` and `analytics` schemas are not exposed.

## 2. API

`render.yaml` describes the API and a database for Render. Any host that runs a Docker image works:

1. Build from `backend/`.
2. Before each release run `alembic upgrade head`.
3. Health check: `/api/health`.
4. Start one instance. Read [scheduling](#5-scheduled-rules) before adding more.

## 3. First user

Run once in the API environment:

```
NEW_USER_PASSWORD='...' python -m app.cli create-user --email you@example.org --name "Your Name" --role admin
```

This also creates the empty organization workspace. It does not add synthetic data. To show the demonstration as well, run `python -m app.cli seed` **with a new `DEMO_PASSWORD`**, because the default one is public.

## 4. Web app

On Vercel, import the repository, set the root directory to `frontend` and add `BACKEND_URL`. Then redeploy whenever that address changes. The browser talks only to the web address, so no cross-origin setup is needed.

## 5. Scheduled rules

Automation rules run when someone presses Run now. To run them on a schedule, choose one:

- Set `SCHEDULER_ENABLED=true` on an API instance that never sleeps.
- Call `python -m app.cli run-automations` from the host's scheduler, for example hourly.

Both are safe to repeat. A database lock stops two runs at once.

## 6. Supabase sign-in

1. Create the MORE360 user first, with the same email address.
2. Create or invite the person in Supabase Auth and require confirmed email.
3. Set `AUTH_PROVIDER=supabase`, `SUPABASE_URL` and `SUPABASE_ANON_KEY`. Set `SUPABASE_JWT_SECRET` only for a project on the older shared secret.

At first sign-in the accounts are linked by confirmed email. Roles stay in MORE360. Turn off public sign-up in Supabase.

## Before real data

- [ ] HTTPS on the public address
- [ ] `APP_ENV=production`, new secret, demo sign-in off
- [ ] Backup made **and restored** once ([how](24-security-and-data-protection.md#backup-and-recovery))
- [ ] Each role signed in and checked
- [ ] Privacy and security review done before any participant record

## Updating and going back

Back up, deploy the API, run migrations, then deploy the web app. To go back, deploy the previous version. If a migration changed the tables, restore the backup instead of guessing.
