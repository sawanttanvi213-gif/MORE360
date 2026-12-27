# Business Requirements Document

Status: draft for stakeholder validation. Version 1.0.

## Purpose

MORE runs real estate, youth, community, marketing, energy, website and administration work at the same time. MORE360 gives leadership one place to see that work, judge whether the organization can carry it, and decide what to prioritize.

## What is known and what is assumed

| Statement | Basis |
|---|---|
| Several projects are started without a central way to coordinate, monitor, prioritize and evaluate them | **Observed** during an internship |
| Information is fragmented, ownership is unclear, reporting is manual, and some projects go quiet without being closed | **Assumed.** Plausible results of the observed problem. No measurement exists yet |
| MORE has seven departments with the names used here | **Assumed** from the project brief |
| A youth cohort lasts six weeks with about 30 participants in six teams | **Stated** in the project brief |
| Leadership will score projects on six criteria | **Assumed.** Weights and rubric are proposals |
| Staff will record hours and weekly updates | **Assumed, and the largest adoption risk** |

Every number in the demonstration workspace is synthetic. None describes MORE.

## Business questions and where they are answered

| # | Question | Where |
|---|---|---|
| 1 | Which projects should we prioritize, postpone, restructure or discontinue? | Strategic Prioritization |
| 2 | Do we have the people, time and money for current commitments? | Teams & Resources, optimizer |
| 3 | Where are resources going? | Financial Analytics, Teams & Resources |
| 4 | Which initiatives give the most value for their cost? | Financial Analytics (cost-effectiveness), Prioritization matrices |
| 5 | Which projects are late, blocked or over budget? | Executive Overview, Project Portfolio |
| 6 | Which programs and campaigns meet their objectives? | Performance Analytics, department workspaces |
| 7 | What happens if we approve a new initiative? | Scenario Planner |
| 8 | How can performance improve? | Performance Analytics, recommended actions |
| 9 | What needs attention this week? | Executive Overview |
| 10 | What measurable impact are we creating? | Performance Analytics (impact) |

## Business requirements

| ID | Requirement | Validate with |
|---|---|---|
| BR-1 | One registry holds every project with an owner, sponsor, objective, dates and next action | Department managers |
| BR-2 | Leadership sees the organization's position within 30 seconds of signing in | Executive Director |
| BR-3 | New initiatives are evaluated before they become active | Executive Director |
| BR-4 | Prioritization is transparent, repeatable and open to a documented override | Executive Director |
| BR-5 | Commitments are checked against staff hours, skills and money | Managers, finance |
| BR-6 | A decision can be tested before it changes live records | Executive Director |
| BR-7 | Financial return is reported only where it exists. Programs use cost-effectiveness | Finance, program leads |
| BR-8 | Department work feeds the same portfolio, finance and people data | Managers |
| BR-9 | Reports come from the same records as the screens | Everyone who writes reports |
| BR-10 | Participant data is minimal, pseudonymous and restricted | Program lead, legal or privacy adviser |
| BR-11 | Synthetic and real data can never mix | System administrator |

## Scope

**In scope:** the fourteen navigation sections, seven department workspaces, CSV and Excel import, reports, in-app notifications, an assistant that works without an external service.

**Out of scope for this version:** payroll, accounting ledger, file storage (documents are links), external email or messaging, participant contact details, native mobile apps.

## Constraints

- A person makes every decision. No score stops a project by itself.
- Real participant records are refused until a privacy and security review is recorded ([security and data protection](24-security-and-data-protection.md)).
- The system runs without paid services.

## Risks

| Risk | Response |
|---|---|
| Staff do not record updates or hours, so capacity figures are wrong | Pilot with one department. Keep updates short. Show missing data as missing |
| Scores are treated as facts | Show evidence, sensitivity and thresholds. Require written reasons for overrides |
| Leadership disagrees with the weights | Weights and thresholds are settings, not code |
| Sensitive youth information is entered in free text | No name fields, training, the review checklist, periodic checks |

## Open questions for stakeholders

1. Who may approve a project, and is there a spending level above which a board decides?
2. What are the official department names, financial year and strategic objectives?
3. Which reports are produced today, for whom, and how long do they take?
4. Is time recorded anywhere now?
5. Which systems hold budgets and expenses?
6. What consent and retention rules apply to youth participants?
