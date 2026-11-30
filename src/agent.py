"""ShopBuddy agent loop (Week 13): the model chooses tools, the program checks and runs them.

One user turn:
  1. send the conversation to the model (with tool descriptions)
  2. if the model asks for tools -> validate, run, send results back -> go to 1
  3. if the model answers with text -> stop
  4. stop anyway after MAX_ROUNDS model calls (protection against endless loops)
"""
import json
from datetime import datetime

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from llm import AGENT_PROMPT, make_llm
from tool_registry import execute, openai_tool_specs

MAX_ROUNDS = 6         # model calls per user turn
MAX_TOOL_CALLS = 12    # tool calls per user turn


def make_agent_llm():
    """Real model with the tool descriptions attached."""
    return make_llm().bind_tools(openai_tool_specs())


def system_message(now: datetime = None) -> SystemMessage:
    now = now or datetime.now()
    return SystemMessage(content=AGENT_PROMPT.format(today=now.date().isoformat(), weekday=now.strftime("%A")))


def _short(result: dict, limit: int = 200) -> str:
    text = json.dumps(result, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "..."


def run_turn(llm, messages: list, user_text: str, approve=None, user_id: str = "demo-user") -> dict:
    """Runs one user turn. `messages` is the conversation so far and is extended in place.

    Returns {"answer": str, "stop_reason": str, "trace": [...], "messages": messages}.
    stop_reason is one of: answered, empty_input, model_error, round_limit.
    """
    trace = []

    def finish(answer, reason):
        return {"answer": answer, "stop_reason": reason, "trace": trace, "messages": messages}

    if not isinstance(user_text, str) or not user_text.strip():
        return finish("Please write what you are looking for.", "empty_input")
    if not messages:
        messages.append(system_message())
    messages.append(HumanMessage(content=user_text.strip()[:2000]))

    tool_calls_used = 0
    for round_no in range(1, MAX_ROUNDS + 1):
        try:
            reply = llm.invoke(messages)
        except Exception as e:  # network error, bad key, rate limit
            return finish(f"Sorry, the model request failed ({type(e).__name__}). Please try again.", "model_error")
        messages.append(reply)

        calls = getattr(reply, "tool_calls", None) or []
        if not calls:
            return finish(reply.content, "answered")

        for call in calls:              # the model may ask for several tools at once
            tool_calls_used += 1
            if tool_calls_used > MAX_TOOL_CALLS:
                result = {"error": "tool call limit for this request reached; answer with what you have"}
            else:
                result = execute(call["name"], call.get("args"), approve=approve, user_id=user_id)
            trace.append({"round": round_no, "tool": call["name"], "args": call.get("args"),
                          "result": _short(result)})
            # every tool call must get an answer with the same id, otherwise the API rejects the next request
            messages.append(ToolMessage(content=json.dumps(result, ensure_ascii=False), tool_call_id=call["id"]))

    return finish("I could not finish this request within the step limit. "
                  "Please make the request more specific.", "round_limit")
