# Semester Week 16 Progress Report

## Completed Work

All work below was done on **18 December 2026**. There were no commits in the Week 16 window before that day.

- Wrote `scripts/run_scenarios.py`: 12 scenarios run with the real model (gpt-4o-mini, temperature 0), each 3 times, each in its own empty folder.
- Run A (before fixes): 31 of 36 runs passed the automatic checks. Reading the answers showed problems that the checks did not see (see `reports/evaluation-report.md`, Failure analysis): a carried-over price filter, answers in the wrong language, translated product names, a contradictory answer for two shops, an uninformative answer when delivery is impossible.
- Fixed them with prompt rules, a program hint after an empty search, language detection in code and new tests; corrected one check of mine that was too strict.
- Run B (after the prompt fixes): 24 of 36; every failure was the language check (answers in Russian to English requests). Then the program started to detect the language itself. Run C (after all fixes): 36 of 36 runs passed the automatic checks.
- Wrote the evaluation report `reports/evaluation-report.md` with the test table, failure analysis, guardrail tests and limitations.
- Saved the evidence in `reports/evidence/`.

## Important Commits

- Commit hash: a064d0c
- Description: Prompt rules for language, names, same-shop claims and empty searches; stricter scenario checks
- Link: https://github.com/ademaabai-glitch/css4007-ai-agents-final/commit/a064d0c

## Current Functionality

- 71 automated tests pass; 12 real-model scenarios with an automatic behaviour check.
- Orders need approval in the program; an injection in a tool result is removed and blocks side-effect tools in that turn.

## Problems Encountered

- The model switched language and translated names; one empty search hid the real reason (delivery to a district).
- My first scenario check for S5 was wrong, which made correct answers look like failures.
- Automatic checks cannot judge whether an answer is true; I read the answers myself.

## Solutions

- Added rules to the system prompt and a hint added by the program; changed the tests and checks accordingly.
- Repeated each scenario 3 times to see variation.

## Next Steps

- Week 17: final README, final report, demo and paper presentation.

## AI Assistance

TODO: write which parts an AI assistant helped with (code, tests, reports) and what you checked yourself.
