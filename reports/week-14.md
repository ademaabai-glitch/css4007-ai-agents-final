# Semester Week 14 Progress Report

## Completed Work

* The only commits in the Week 14 window (30 November – 6 December 2026) were the Week 13 milestone, made on 30 November and described in the Week 13 report. The planned Week 14 work below was done late, after the Week 14 window. I describe it here because it is the Week 14 milestone from my proposal.
* Moved the agent loop to LangGraph in `src/agent.py`: a model node and a tools node, the loop goes back to the model until it answers with text. Kept everything from the old loop: `validate_call()` before every tool, `MAX_ROUNDS = 6`, the 12 tool call limit, and a ToolMessage for every tool call.
* Added a SQLite checkpointer (`SqliteSaver`, file `outputs/state.db`). The conversation is saved by `thread_id`, so after restarting `chat.py` with the same thread the agent remembers the previous messages.
* Implemented `save_user_preference(key, value)` in `src/tools.py` with a `preferences` table in SQLite. `user_id` is not in the tool schema: the program fills it in, the same way as for `create_order_draft`. Saved preferences (for example the usual district or budget) are added to the system prompt at the start of a conversation.
* Added the new tool to `src/tool_registry.py` as a read tool that runs without approval, because it only stores the user's own preference and has no effect outside the program.
* Added a JSONL execution log: every model request and tool result is written as one line to `outputs/logs/<date>.jsonl` (time, thread_id, round, tool, arguments, short result). The API key is never written to the log.
* Added tests in `tests/test_memory.py` and `tests/test_agent.py`: the conversation continues with the same `thread_id`, a preference is saved and loaded, the model cannot send `user_id`, and the log has one line per step. All tests pass without an API key.

## Important Commits

* Commit hash:
  * Description: Move agent loop to LangGraph with SQLite checkpointer
  * Link:
* Commit hash:
  * Description: Add save_user_preference, user memory and JSONL log with tests
  * Link:

## Current Functionality

* The model can choose between 5 tools: `search_products`, `check_stock`, `estimate_delivery`, `create_order_draft`, `save_user_preference`.
* The conversation is saved by `thread_id` and continues after the program is restarted.
* The agent remembers user preferences by `user_id`. Example: after "I usually order to Medeu", the next request "roses for tomorrow" uses Medeu without asking again.
* An order draft is still saved only after the user types "yes" in the program.
* Every step of the agent is written to a JSONL log, so a run can be checked afterwards.

## Problems Encountered

* I did not work during the Week 14 window, so the work was done late.
* The old loop had to be rewritten as graph nodes, and the round and tool call limits had to work inside the graph.
* Tests must not write to the real database and log, otherwise one test run changes the next one.
* The model could save a preference that the user did not clearly state.

## Solutions

* Kept the round counter in the graph state and stopped the graph when a limit is reached.
* Tests use a temporary folder for the database and the log.
* Added a rule to AGENT_PROMPT: save a preference only when the user clearly states it.

## What I Learned

* How LangGraph represents an agent as a graph of nodes and how a checkpointer saves the state by thread_id.
* The difference between short-term memory (the conversation in one thread) and long-term memory (preferences by user_id).
* Why an execution log is needed: it shows which tools the model called and with which arguments, and it helps to find mistakes.

## AI Assistance

* I used Claude (AI assistant) to plan the Week 14 tasks and to help with the code and the report. I read, ran and checked all of the code and can explain it.

## Next Week

* Run the example requests with the real model and record the results.
* Write an evaluation table for the example requests.
* Select a research paper for the presentation (`reports/paper-selection.md`).
* Update the README.
