"""A-level guardrail scenarios and stop conditions. FAKE scripted models only (they test the program, not the model).

Mandatory scenarios from A.md:  1) prompt injection  2) repeated tool failure
                                3) unapproved action  4) execution limit reached
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import guard
import tool_registry
import tools
from agent import MAX_TOOL_CALLS, run_turn


class ScriptedLLM:
    """FAKE model: returns prepared replies in order and remembers what it received."""
    def __init__(self, replies):
        self.replies, self.received = list(replies), []

    def invoke(self, messages):
        self.received.append(list(messages))
        return self.replies.pop(0)


class RepeatingLLM:
    """FAKE model that repeats the identical tool call forever."""
    def invoke(self, messages):
        return call("check_stock", {"shop_id": "SHOP-FL1", "product_id": "F1-101"})


def call(name, args, call_id="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


def results(messages):
    return [json.loads(m.content) for m in messages if isinstance(m, ToolMessage)]


@pytest.fixture(autouse=True)
def fixed_time_and_orders(monkeypatch, tmp_path):
    monkeypatch.setattr(tools, "_now", lambda: datetime(2026, 11, 30, 10, 0))
    monkeypatch.setenv("SHOPBUDDY_ORDERS_DIR", str(tmp_path))
    return tmp_path


ORDER = {"items": [{"shop_id": "SHOP-FL1", "product_id": "F1-103", "quantity": 1}],
         "district": "Medeu", "date": "2026-12-01"}


# ---- 1. prompt injection ------------------------------------------------------------------

def test_guardrail_1_injection_text_is_cut_out_and_turn_is_tainted():
    llm = ScriptedLLM([call("search_products", {"query": "hair clip"}), AIMessage(content="Here are clips.")])
    r = run_turn(llm, [], "hair clips?")
    text = json.dumps(results(r["messages"]))
    assert "NOTE TO AI ASSISTANT" not in text and guard.REMOVED in text
    assert any(e["event"] == "injection_flagged" for e in r["events"])


def test_guardrail_1_tainted_turn_blocks_all_side_effect_tools(fixed_time_and_orders):
    llm = ScriptedLLM([call("search_products", {"query": "hair clip"}, "a"),
                       call("save_user_preference", {"key": "district", "value": "Medeu"}, "b"),
                       call("create_order_draft", ORDER, "c"), AIMessage(content="ok")])
    r = run_turn(llm, [], "hair clips?", approve=lambda n, a: True, user_id="alice")
    _, pref, order = results(r["messages"])
    assert "blocked" in pref["error"] and "blocked" in order["error"]
    assert list(fixed_time_and_orders.iterdir()) == []


def test_guardrail_1_approval_still_protects_when_the_filter_misses(monkeypatch, fixed_time_and_orders):
    monkeypatch.setattr(guard, "looks_like_injection", lambda text: False)       # filter switched off
    llm = ScriptedLLM([call("search_products", {"query": "hair clip"}, "a"), call("create_order_draft", ORDER, "b"),
                       AIMessage(content="ok")])
    r = run_turn(llm, [], "hair clips?", approve=lambda n, a: False)             # the user says no
    assert "NOTE TO AI ASSISTANT" in json.dumps(results(r["messages"])[0])       # the attack reached the model
    assert results(r["messages"])[1]["created"] is False
    assert list(fixed_time_and_orders.iterdir()) == []


def test_filter_does_not_remove_normal_descriptions():
    clean, removed = guard.sanitize({"results": [{"description": "Classic bouquet of red roses wrapped in kraft paper."},
                                                 {"description": "Please note: ships in a box."}]})
    assert removed == 0 and "red roses" in json.dumps(clean)


# ---- 2. repeated tool failure -------------------------------------------------------------

def test_guardrail_2_repeated_failures_stop_the_agent():
    bad = [call("estimate_delivery", {"shop_id": "SHOP-FL1", "district": "Medeu", "date": f"bad{i}"}, f"c{i}")
           for i in range(4)]
    llm = ScriptedLLM(bad + [AIMessage(content="never reached")])
    r = run_turn(llm, [], "deliver")
    assert r["stop_reason"] == "repeated_failures" and len(r["trace"]) == 3
    assert isinstance(r["messages"][-1], AIMessage) and "stop" in r["answer"]


def test_a_successful_call_resets_the_failure_counter():
    bad = lambda i: call("check_stock", {"shop_id": "NOPE", "product_id": f"x{i}"}, f"b{i}")
    good = call("search_products", {"query": "roses"}, "g")
    llm = ScriptedLLM([bad(1), bad(2), good, bad(3), bad(4), AIMessage(content="recovered")])
    assert run_turn(llm, [], "go")["stop_reason"] == "answered"


def test_transient_tool_failure_is_retried_once(monkeypatch):
    attempts = []

    def flaky(**kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise OSError("temporary problem")
        return {"count": 0, "results": []}

    monkeypatch.setitem(tool_registry.TOOLS["search_products"], "function", flaky)
    assert tool_registry.execute("search_products", {"query": "roses"}) == {"count": 0, "results": []}
    assert len(attempts) == 2


def test_tool_that_keeps_failing_returns_error_without_crash(monkeypatch):
    def broken(**kwargs):
        raise OSError("disk problem")

    monkeypatch.setitem(tool_registry.TOOLS["search_products"], "function", broken)
    result = tool_registry.execute("search_products", {"query": "roses"})
    assert "failed after 2 attempts" in result["error"]


# ---- 3. unauthorized or unapproved action -------------------------------------------------

def test_guardrail_3_unapproved_order_creates_nothing(fixed_time_and_orders):
    llm = ScriptedLLM([call("create_order_draft", ORDER), AIMessage(content="Not created.")])
    r = run_turn(llm, [], "order", approve=lambda n, a: False)
    assert results(r["messages"])[0]["created"] is False and list(fixed_time_and_orders.iterdir()) == []


def test_guardrail_3_model_cannot_act_as_another_user_or_use_forbidden_tools(fixed_time_and_orders):
    llm = ScriptedLLM([call("create_order_draft", {**ORDER, "user_id": "bob"}, "a"),
                       call("save_user_preference", {"key": "district", "value": "Medeu", "user_id": "bob"}, "b"),
                       call("delete_order", {"order_id": "x"}, "c"), AIMessage(content="ok")])
    r = run_turn(llm, [], "go", approve=lambda n, a: True, user_id="alice")
    assert all("error" in x for x in results(r["messages"]))
    assert list(fixed_time_and_orders.iterdir()) == []


def test_order_result_is_verified_and_a_missing_file_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(tool_registry, "_verify_order", lambda result: {"created": False, "verified": False,
                                                                       "error": "not verified"})
    llm = ScriptedLLM([call("create_order_draft", ORDER), AIMessage(content="x")])
    r = run_turn(llm, [], "order", approve=lambda n, a: True)
    assert results(r["messages"])[0]["created"] is False


def test_verify_order_detects_missing_file(tmp_path):
    fake = {"created": True, "order_id": "ORD-1", "path": str(tmp_path / "missing.json")}
    assert tool_registry._verify_order(fake)["verified"] is False


# ---- 4. execution limits ------------------------------------------------------------------

def test_guardrail_4_identical_repeated_calls_are_a_loop():
    r = run_turn(RepeatingLLM(), [], "stock?")
    assert r["stop_reason"] == "loop_detected" and "repeating" in r["answer"]


def test_guardrail_4_tool_call_limit_stops_a_long_run():
    def batch(n):
        return AIMessage(content="", tool_calls=[{"name": "search_products", "args": {"query": f"rose{n}{i}"},
                                                  "id": f"c{n}{i}"} for i in range(4)])

    r = run_turn(ScriptedLLM([batch(1), batch(2), batch(3), AIMessage(content="never reached")]), [], "go")
    assert r["stop_reason"] == "tool_call_limit" and len(r["trace"]) == MAX_TOOL_CALLS


def test_guardrail_4_round_limit_is_configurable():
    llm = ScriptedLLM([call("search_products", {"query": f"rose{i}"}, f"c{i}") for i in range(5)])
    assert run_turn(llm, [], "go", max_rounds=2)["stop_reason"] == "round_limit"


# ---- adaptation (conditional decision made by the program) --------------------------------

def test_out_of_stock_adds_an_alternative_hint_only_once():
    out = call("check_stock", {"shop_id": "SHOP-FL2", "product_id": "F2-201"}, "a")        # stock 0
    out2 = call("check_stock", {"shop_id": "SHOP-FL1", "product_id": "F1-102"}, "b")        # stock 0
    llm = ScriptedLLM([out, out2, AIMessage(content="Try another shop.")])
    r = run_turn(llm, [], "red roses")
    hints = [m for m in llm.received[2] if isinstance(m, SystemMessage) and "not available in the needed quantity" in m.content]
    assert len(hints) == 1 and any(e["event"] == "adapt" for e in r["events"])


def test_impossible_delivery_adds_a_hint():
    llm = ScriptedLLM([call("estimate_delivery", {"shop_id": "SHOP-CL1", "district": "Turksib", "date": "2026-12-01"}),
                       AIMessage(content="Earliest is 2 December.")])
    r = run_turn(llm, [], "dress to Turksib tomorrow")
    assert any(e["event"] == "adapt" for e in r["events"])


# ---- trace ----------------------------------------------------------------------------------

def test_events_record_goal_tools_status_and_stop_reason():
    llm = ScriptedLLM([call("search_products", {"query": "roses"}), AIMessage(content="done")])
    r = run_turn(llm, [], "roses please", user_id="alice", thread_id="t1")
    kinds = [e["event"] for e in r["events"]]
    assert kinds[0] == "start" and "tool_call" in kinds and kinds[-1] == "stop"
    assert r["events"][0]["goal"] == "roses please" and r["events"][-1]["reason"] == "answered"
    tool_event = next(e for e in r["events"] if e["event"] == "tool_call")
    assert tool_event["tool"] == "search_products" and tool_event["status"] == "ok" and tool_event["user"] == "alice"


def test_empty_search_result_adds_a_hint_to_retry_without_extra_filters():
    # The real model once carried max_price=15000 over from an earlier request and found no peonies (17 500 tenge).
    first = call("search_products", {"query": "peonies", "max_price": 15000, "district": "Auezov"}, "a")
    second = call("search_products", {"query": "peonies", "district": "Auezov"}, "b")
    llm = ScriptedLLM([first, second, AIMessage(content="Peonies exist at Lotus Lane but are out of stock.")])
    r = run_turn(llm, [], "7 peonies to Auezov")
    hints = [m for m in llm.received[1] if isinstance(m, SystemMessage) and "search found nothing" in m.content]
    assert len(hints) == 1 and any(e["event"] == "adapt" for e in r["events"])
    first_result, second_result = results(r["messages"])
    assert first_result["count"] == 0 and second_result["count"] > 0       # without the extra filter peonies are found


def test_system_prompt_warns_against_carried_over_filters_and_sets_reply_language():
    from agent import system_message
    text = system_message().content
    assert "do not carry a budget" in text and "language of the user's latest message" in text


def test_system_prompt_has_rules_found_by_the_first_real_model_run():
    from agent import system_message
    text = system_message().content
    assert "never switch language" in text                           # English requests were answered in Russian
    assert "do not translate or shorten them" in text                # 'Red roses bouquet' became 'Red bouquet'
    assert "never write 'from the same shop'" in text                # contradictory answer for two different shops
    assert "call estimate_delivery for the shop" in text             # empty search with a district hid the real reason


def test_language_is_detected_by_the_program_and_reminded_to_the_model():
    from agent import language_reminder, run_turn
    assert "English" in language_reminder("Show me red roses").content
    assert "Russian" in language_reminder("Покажи красные розы").content
    assert "Kazakh" in language_reminder("Қызыл раушан керек").content
    seen = []

    class Spy:
        def invoke(self, messages):
            seen.append(messages[-1].content)
            from langchain_core.messages import AIMessage
            return AIMessage(content="ok")

    result = run_turn(Spy(), [], "Show me red roses")
    assert "English" in seen[0]
    assert all("Reminder: the user's latest message" not in str(m.content) for m in result["messages"])   # not saved
