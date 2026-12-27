# Five-Minute Interview Demonstration

Choose **Full** at the top before you start. The script uses the names of the full view.

**Before:** run `python -m app.cli seed --reset --all-departments`, sign out, and set the browser to about 1440 pixels wide. Read the current numbers on screen, because they move slightly with the seed date.

**Say first:** “This is working software with synthetic data. MORE has not adopted it.”

| Time | Show | Say |
|---|---|---|
| 0:00 | Sign-in page, Executive Director | “Projects were being started without a central way to coordinate or prioritize them. MORE360 is the decision layer that was missing.” |
| 0:25 | Executive Overview, open the Marketing capacity issue | “Five measures, then what needs a decision. Each issue shows its evidence, why it matters and what to do.” |
| 0:55 | Teams & Resources | “Marketing is over its hours. These are the people and the projects competing for them.” |
| 1:20 | Strategic Prioritization, tick Cohort 5 and Quarterly Print Magazine, Compare | “Six weighted criteria with a rubric. It explains the difference point by point. A score never stops a project.” |
| 1:55 | Sensitivity | “Would other weights change the answer? This shows which ranks are stable.” |
| 2:15 | Portfolio optimizer | “A mixed-integer model picks the best set that staff, skills and budget allow, and says why the rest did not fit.” |
| 2:50 | Scenario Planner, A, B and C | “Can we launch another cohort? Now, no: we are short of facilitators. With a part-time hire, yes. If we wait, yes, and cheaper.” |
| 3:35 | Approve a scenario | “Until this point nothing live has changed. Only the executive can approve.” |
| 3:55 | AI Business Assistant, “Explain the recommended scenario” | “It uses approved functions, never writes a query, and lists its sources. This is running with no API key.” |
| 4:20 | Reports, executive decision report, PDF | “The board gets the options, the trade-off and the decision.” |
| 4:40 | Performance Analytics, model section | “A delay model was trained and tested. It did not beat the average, so the system keeps it off.” |

**Close:** “Next I would validate the assumptions with stakeholders, record baselines and pilot one department.”

## Likely questions

- **Why not a project tool from the market?** Many track work well. This one is about choosing between projects under limited staff and money.
- **How do you know the numbers are right?** Reports are reconciled with source records in the tests, and one calculation feeds every page.
- **What about young people's data?** There is no field for a name. Records are restricted in the database, and real ones are refused until a privacy review is recorded.
- **What would you change?** Test with users earlier, and check it under load.
- **What did AI do?** Claude wrote the code, tests and documents. I found the problem, wrote the brief, chose the scope and the roles, and directed each version. Then name one choice you made and why.
