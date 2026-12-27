# Security and Data Protection

## Controls

| Area | Control |
|---|---|
| Sign-in | Argon2 password hashes, 12-character minimum, lockout for 15 minutes after five failures, same message for unknown email and wrong password |
| Session | httpOnly, SameSite cookie, Secure in production, 8 hours. Changing a role or password signs the person out everywhere |
| Forged requests | Changes need a custom header that another site cannot send |
| Permissions | Checked in the API and repeated by row-level security in PostgreSQL |
| Workspaces | Each row belongs to one workspace. Row policy and foreign key both enforce it |
| Input | Typed validation, database checks, limited import size, spreadsheet formulas made harmless in exports |
| Browser | Content security policy, no framing, no referrer to other sites |
| Audit | Changes recorded with person and date. The application role cannot edit or delete entries. Amounts are left out |
| Secrets | Environment variables only. Production refuses the default secret |
| External services | All off until configured |

## Who can see what

| Role | Changes | Finances | Participant records |
|---|---|---|---|
| Executive Director | All departments, approvals | All | Yes |
| Business Analyst | All departments | All | No |
| Department Manager | Own department | Own department | Yes, only in the department that runs the program |
| Program Coordinator | Own department | None | Yes, only in the department that runs the program |
| Employee or Intern | Own tasks | None | No |
| Read-Only Viewer | Nothing | None | No |
| System Administrator | Records, users, settings | None | No |

Project names, tasks and status are visible across departments on purpose, because shared visibility is the problem being solved.

## Participant data

- A participant is a code, a cohort, a team, an enrollment date and a status. There is no field for a name, contact detail, birth date or health information.
- The list that links codes to names stays **outside** MORE360, with one named keeper.
- Survey feedback is free text. Staff must remove names before saving.
- Small groups can identify people. Think before sharing results for a team of five.
- There is no risk score or prediction for any participant.

### Review before real participant records

The organization workspace refuses participants, attendance and surveys, in the API and in the database, until the Executive Director records a completed review in **Settings, Privacy and security review**. Recording it is a formal statement, not a technical check, so complete this list first with someone qualified in the laws that apply to you.

- [ ] Legal basis, and guardian consent where needed
- [ ] Privacy notice for participants and guardians
- [ ] Each recorded field is needed for a stated purpose
- [ ] Keeper and storage of the code list
- [ ] Who has the Coordinator, Manager and Executive roles
- [ ] Hosting location and provider contracts
- [ ] Retention period agreed and set
- [ ] Backup restored successfully
- [ ] Steps and contact person for a data breach
- [ ] How a request to see or delete a record is handled
- [ ] Language model off, or approved with its provider
- [ ] Independent security test of the hosted system

Reviewer: ______________ Date: ______________ Next review: ______________

If the review is withdrawn, new records are refused again. Existing ones stay and can be deleted.

## Backup and recovery

Back up at least daily, keep copies in a second place, and **test a restore every quarter**.

```
pg_dump --format=custom --no-owner "$DATABASE_ADMIN_URL" > more360.dump
```

To restore into an empty database, create the restricted role first, because roles are not part of the dump:

```
psql "$NEW_DATABASE_URL" -c 'CREATE ROLE more360_app NOLOGIN; GRANT more360_app TO current_user;'
pg_restore --no-owner --dbname "$NEW_DATABASE_URL" more360.dump
```

Then sign in with each role, compare the number of projects and total expenses, and confirm that a viewer sees no amounts. These addresses use `postgresql://`, without `+psycopg`. Backups contain everything, so encrypt them and limit access.

Agree with leadership how much data may be lost and how long a recovery may take. Nothing is promised here.

## Retention

| Record | Default | Setting |
|---|---|---|
| Participants, attendance, surveys | 1,095 days after the cohort ends | Keep participant records for |
| Audit trail | 2,555 days | Keep the audit trail for |
| Everything else | Until deleted or archived | None |

Nothing is deleted automatically. An administrator runs this on a schedule you choose:

```
python -m app.cli apply-retention            # shows what would be deleted
python -m app.cli apply-retention --confirm  # deletes it for good
```

The defaults are placeholders. Set them from your legal advice. Backups keep deleted records until they expire too.

## Known limits

- Lockout is per account. There is no limit per network address, so add one at the host or proxy.
- There is no multi-factor sign-in with built-in accounts. Supabase can provide it, but MORE360 does not yet ask for the second step.
- Documents are links. Their real protection is wherever the file is stored.
- The content security policy allows inline scripts, which Next.js needs without extra setup.
- No independent penetration test has been done.
