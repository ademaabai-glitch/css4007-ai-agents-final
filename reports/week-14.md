# Semester Week 14 Progress Report

## Completed Work

**Correction.** An earlier version of this report (commit "Update week-14.md", 13 December 2026) described work that was not in the repository: a LangGraph agent, a SQLite checkpointer and tests that did not exist. That text was wrong and is replaced by this report. The only commits in the Week 14 window (30 November - 6 December) were the Week 13 milestone, made on 30 November. The Week 14 work below was done on **18 December 2026**, after the Week 14 window. I report it here because it is the Week 14 milestone of my proposal.

- Changed the agent loop in `src/agent.py` into a loop with an explicit execution state (`AgentState`): round counter, number of tool calls, failed rounds, repeated calls, flags, trace and stop reason. Kept the earlier checks (`validate_call()` before every tool, an answer for every tool call id).
- Defined stop conditions: `answered`, `empty_input`, `model_error`, `round_limit` (6 model calls), `tool_call_limit` (12 tool calls), `repeated_failures` (3 rounds in a row where every tool call failed) and `loop_detected` (the same tool call with the same arguments repeated).
- Added a conditional decision made by the program: if a tool result shows that an item is unavailable or that delivery on the date is impossible, the program adds a hint to the conversation to look for an alternative (once per turn).
- Added `src/memory.py` (SQLite, file `outputs/shopbuddy.sqlite3`): saved conversations by `thread_id` (the same thread continues after a restart) and user preferences by `user_id` (language, usual district, clothing size). A thread belongs to one user.
- Added the fifth tool `save_user_preference` to `src/tool_registry.py` with a new permission level `own_data`: the program fills in `user_id`, the model cannot send it. The saved preferences are added to the system prompt at the start of each turn.
- Added `src/tracing.py`: every step (goal, model reply, tool call with arguments and short result, adaptation, stop reason) is written as one JSON line to `outputs/logs/<date>.jsonl`. No keys and no private reasoning are logged.
- Updated `src/chat.py` (`--user` and `--thread` options, saved conversations) and `tests/test_agent.py`; added `tests/conftest.py` and `tests/test_memory.py` (10 tests).
- Selected the research paper and filled `reports/paper-selection.md`.

## Important Commits

- Commit hash: 517974f
- Description: Add agent state, stop conditions, SQLite memory, save_user_preference and execution log
- Link: https://github.com/ademaabai-glitch/css4007-ai-agents-final/commit/517974f

- Description: The paper selection and the correction of this report are in the commit that contains this file (its hash is shown by `git log`).

## Current Functionality

- The model can choose between 5 tools: `search_products`, `check_stock`, `estimate_delivery`, `create_order_draft`, `save_user_preference`.
- A conversation is saved by `thread_id` and continues after the program is restarted; preferences are saved by `user_id` and used in new conversations.
- An order draft is still created only after the user types "yes" in the program.
- Every run is written to a JSON-lines log.
- All tests pass without an API key (run `python3 -m pytest -q`; result: 67 tests passed).
- Not done yet: runs with the real model and an evaluation of its answers (planned for Week 16).

## Problems Encountered

- I did not work during the Week 14 window, so the work was done late.
- The old loop returned only a text answer; saving a conversation needs the messages in a well-formed order (a tool result must stay together with its tool call), so history is cut by whole turns.
- Tests must not write to the real database and log, otherwise one test run changes the next one.
- Several identical tool calls in a row are a sign of a loop, but one failed call must not stop the agent.

## Solutions

- Messages are saved with my own small serializer (type, text, tool calls, tool call id) and trimmed to the last 8 user turns.
- `tests/conftest.py` gives every test its own temporary database and log folder.
- Failures are counted per round (a round fails only if every tool call in it failed), and a successful call resets the counter. Identical repeated calls are counted separately.
- Deviation from the proposal: the proposal planned LangGraph with its SQLite checkpointer. I implemented the same flow (model step, tools step, conditional stop) and the saving of conversations myself in plain Python, because it is easier for me to test and explain. A framework is not required for A level.

## What I Learned

- The difference between short-term memory (the messages of one thread) and long-term memory (preferences of one user).
- Why stop conditions must be written in code, not left to the model: round limit, tool call limit, repeated calls, repeated failures.
- Why the model must not control `user_id` or confirmation.
- Why an execution log is needed: it shows which tools were called with which arguments and why the agent stopped.

## AI Assistance

I used Claude (an AI assistant) to write most of the code described in this report and to draft the report text. TODO: delete this line only after I have read all of the code, run the tests myself and can explain how the agent state, the stop conditions and the memory work.

## Next Week

- Guardrails for untrusted text in tool results, output verification and failure recovery (Week 15 milestone).
- Guardrail tests: prompt injection, repeated tool failure, unapproved action, execution limit.
- Runs with the real model, evaluation table, final report.
