# Semester Week 15 Progress Report

## Completed Work

* The Week 15 work below was done late, after the Week 15 window (7–13 December 2026), and after the Week 14 work.
* Ran the example requests from the proposal with the real model (`gpt-4o-mini`): red roses to Medeu for tomorrow, a black dress size M, a district that the shop does not serve, and an out-of-stock product. Saved the transcripts and the JSONL logs to `outputs/`.
* Tested the prompt injection in product A1-110 with the real model: the order draft is not saved without the user's "yes", because `confirmed` is set only by the program.
* Wrote an evaluation table in `reports/evaluation.md`: for every request, which tools the model called, whether the answer was correct, and whether it invented any facts.
* Selected a research paper for the presentation and described it in `reports/paper-selection.md`: why I chose it and how it relates to ShopBuddy.
* Updated the README: how to install, run the chat and run the tests.

## Important Commits

* Commit hash:
  * Description: Add real-model run results and evaluation table
  * Link:
* Commit hash:
  * Description: Add paper selection and update README
  * Link:

## Current Functionality

* The full agent works with the real model: 5 tools, saved conversations by `thread_id`, user preferences by `user_id`, approval before an order draft, and a JSONL log.
* The evaluation table shows how the agent behaves on the example requests.
* All tests pass without an API key.

## Problems Encountered

* I was behind schedule, so the Week 15 work was done late.
* Real-model answers are different on each run, so one run is not enough to judge the agent.
* It was hard to decide when an answer counts as correct.

## Solutions

* Ran each important request more than once and kept the logs.
* Defined simple criteria before checking: correct tools, facts only from tool results, no order without approval.

## What I Learned

* Why tests with a fake model and runs with the real model check different things: the first checks the program, the second checks the model's behaviour.
* How to evaluate an agent with clear criteria instead of a general impression.
* That the guardrail in the program works even when the model reads injected text.

## AI Assistance

* I used Claude (AI assistant) to plan the Week 15 tasks and to help with the report. I read, ran and checked all of the code and can explain it.

## Next Week

* Prepare the presentation of the research paper.
* Write the final report with the evaluation results.
* Final clean-up and testing before submission.
