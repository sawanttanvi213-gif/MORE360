# AI Governance and Limitations

## What the assistant is

MORE Insights answers from fourteen approved analyses. Each is a tested backend function that runs with the user's own permissions. By default no language model is involved: keywords choose the analysis and a template writes the answer.

## With a language model turned on

| Step | Model does | Model does not |
|---|---|---|
| 1 | Picks one analysis from the fixed list, as structured output | Write SQL, call other functions or see the database |
| 2 | Rewords the answer, interpretation and recommendation | Supply numbers |

After step 2, every number in the new text is compared with the evidence. If one is not there, the text is discarded and the built-in answer is shown. The same happens on any error.

The number check catches invented figures. It does **not** catch a wrong name, a wrong cause or a changed emphasis, so the evidence and links always stay beside the text.

## What is sent to the provider

The question as typed, and the evidence of that one analysis. The evidence may include project names, staff names, hours and, for users with finance access, amounts. Participant rows are never included, only cohort totals. Users can still type personal information into a question, so tell them not to.

Before turning it on: agree on a provider, sign its data terms, and inform staff. Then set `AI_PROVIDER=openai`, `OPENAI_API_KEY` and `OPENAI_MODEL`. `OPENAI_BASE_URL` can point to another compatible service.

**The live connection has not been tested.** The tests use a stand-in for the provider.

## How answers are labelled

Verified data, calculated finding, hypothesis and recommendation are marked separately. Each answer lists source records and limitations. A question outside the approved analyses gets a plain refusal with examples.

## Rules

1. No automated decision. Scores, plans and answers are advice.
2. No risk scores for individual participants or minors.
3. No use of task or time data to rate an employee.
4. No causal claims from observational data.
5. Models trained on synthetic data are labelled as demonstrations.
6. A model that does not beat its simple baseline stays off.

## Known risks

| Risk | Control | Remaining |
|---|---|---|
| Weights reflect the bias of whoever sets them | Visible weights, sensitivity, override log | Needs yearly review |
| Unfunded community work scores low on financial feasibility | Impact weighs more, override possible | Watch the pattern across departments |
| Prompt text hidden in project fields | Evidence is marked as data, tools are fixed | Wording could still be influenced |
| Overtrust | Limits shown in each answer | Training |

## Review

Once a quarter: sample 20 answers against their sources, list the overrides, check the model gates, and record who reviewed them.
