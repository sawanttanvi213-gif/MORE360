# Project Case Study: MORE360

A decision-support platform for an organization that runs seven kinds of work at once. **Working software with synthetic data. It has not been adopted by MORE, and no business result is claimed.**

## Situation

During an internship at MORE, one problem stood out: projects were started without a central way to coordinate, monitor, prioritize or evaluate them. The likely effects, such as double-booked staff and quiet projects, were treated as assumptions to test.

## Task

Turn scattered operational information into decisions leadership can defend. The defining question was not “what are we working on?” but “what should we do next, and can we carry it?”

## Who did what

Tanvi Sawant found the problem, wrote the brief, supplied the artwork, chose the scope and roles, and directed each version. Claude, Anthropic's AI model, wrote the code, tests and documents.

## Approach

| Decision | Why |
|---|---|
| Start from ten business questions | Each page had to help answer at least one |
| Keep observed problems apart from assumptions | The documents say which is which, with an interview guide |
| Calculate every number once | Pages, reports and the assistant cannot disagree |
| Test decisions on a copy | Scenarios cannot touch live records before approval |
| Let models switch themselves off | A weak prediction is worse than none |
| Enforce privacy in the database | Rules hold even if a page has a mistake |

## What was built

- A portfolio registry with a controlled path from proposal to closure
- Weighted scoring with comparison, sensitivity and documented overrides
- Capacity planning and a mixed-integer optimizer that explains its answers
- A scenario planner with ten kinds of change
- Finance, performance and impact analytics that keep return and social value apart
- Seven department workspaces on shared data. The demonstration now opens with Marketing, MOREtv and Youth, a team of four, and a separate view for each person
- An assistant that works offline and cites its records
- Ten reports, imports, automation and an audit trail

## The demonstration story

This is the full demonstration, with every department. In the synthetic organization, Marketing is planned at about 121% of its hours. Leadership wants a second youth cohort. Launching now is short of facilitators. A part-time facilitator for 20 hours a week makes it fit, for about $9,120. Waiting until the current cohort ends also fits and costs less, but starts later. The Executive Director chooses, and the report records why. These figures are fictional and shift slightly with the date the demonstration is created.

## What was hard

- **Double counting time.** An assignment and its tasks describe the same hours. Taking the greater of the two solved it.
- **Overbooked people in a feasible plan.** The optimizer can move work between people with the same skill, and the heatmap cannot. Both are shown and the difference is explained.
- **Being honest about prediction.** The delay model was trained and tested, did not beat the average, and stays off.
- **Reporting a decision after it was made.** The first version compared a scenario with the plan it had just changed. The original plan is now stored with it.

## Evidence

Test results and known gaps are in [BUILD_STATUS.md](../BUILD_STATUS.md).

## Next

Validate the requirements, record baselines, and pilot one department for six weeks. Benefits would be measured as described in [measuring benefits](26-measuring-benefits.md).

## Skills shown

Requirements analysis, process mapping, multi-criteria decision analysis, optimization, financial analysis, data modeling, privacy by design, and directing an AI model to build and test software.
