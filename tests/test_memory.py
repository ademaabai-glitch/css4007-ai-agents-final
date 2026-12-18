"""Memory tests: preferences by user_id, conversations by thread_id, execution log. FAKE scripted model, no API key."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

SRC = str(Path(__file__).resolve().parents[1] / "src")
sys.path.insert(0, SRC)

import memory
import tools
from agent import chat_turn


class ScriptedLLM:
    """FAKE model: returns prepared replies in order and remembers what it received."""
    def __init__(self, replies):
        self.replies, self.received = list(replies), []

    def invoke(self, messages):
        self.received.append(list(messages))
        return self.replies.pop(0)


def call(name, args, call_id="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


@pytest.fixture(autouse=True)
def fixed_time(monkeypatch, tmp_path):
    monkeypatch.setattr(tools, "_now", lambda: datetime(2026, 11, 30, 10, 0))
    monkeypatch.setenv("SHOPBUDDY_ORDERS_DIR", str(tmp_path))


def test_preference_is_saved_by_the_tool_and_used_in_the_next_conversation():
    llm = ScriptedLLM([call("save_user_preference", {"key": "district", "value": "medeu"}), AIMessage(content="Saved.")])
    chat_turn(llm, "I usually order to Medeu", user_id="alice", thread_id="t1")
    assert memory.get_preferences("alice") == {"district": "Medeu"}
    later = ScriptedLLM([AIMessage(content="ok")])
    chat_turn(later, "roses for tomorrow", user_id="alice", thread_id="t2")             # a NEW thread
    assert "district=Medeu" in later.received[0][0].content
    other = ScriptedLLM([AIMessage(content="ok")])
    chat_turn(other, "roses", user_id="bob", thread_id="t3")
    assert "district=" not in other.received[0][0].content


def test_invalid_preferences_are_refused():
    bad = [("password", "x"), ("district", "Atlantis"), ("clothing_size", "enormous"), ("language", "klingon"), ("district", "")]
    for key, value in bad:
        assert memory.save_user_preference("alice", key, value)["saved"] is False
    assert memory.save_user_preference("../alice", "language", "ru")["saved"] is False
    assert memory.get_preferences("alice") == {}


def test_model_cannot_choose_whose_preference_is_saved():
    llm = ScriptedLLM([call("save_user_preference", {"key": "language", "value": "ru", "user_id": "bob"}),
                       AIMessage(content="ok")])
    chat_turn(llm, "use Russian", user_id="alice", thread_id="t1")
    assert memory.get_preferences("bob") == {} and memory.get_preferences("alice") == {}


def test_conversation_continues_in_the_same_thread():
    chat_turn(ScriptedLLM([AIMessage(content="Which district?")]), "I need roses", user_id="alice", thread_id="t1")
    second = ScriptedLLM([AIMessage(content="ok")])
    chat_turn(second, "Medeu", user_id="alice", thread_id="t1")
    sent = [m.content for m in second.received[0] if isinstance(m, (HumanMessage, AIMessage))]
    assert sent == ["I need roses", "Which district?", "Medeu"]


def test_tool_calls_survive_saving_and_loading():
    chat_turn(ScriptedLLM([call("search_products", {"query": "roses"}, "x1"), AIMessage(content="found")]),
              "roses", user_id="alice", thread_id="t1")
    loaded = memory.load_thread("t1", "alice")
    ai_with_call = next(m for m in loaded if isinstance(m, AIMessage) and m.tool_calls)
    tool_msg = next(m for m in loaded if isinstance(m, ToolMessage))
    assert ai_with_call.tool_calls[0]["id"] == tool_msg.tool_call_id == "x1"
    assert not isinstance(loaded[0], SystemMessage)                       # the system prompt is rebuilt every turn


def test_other_user_cannot_read_my_thread_and_threads_are_separate():
    chat_turn(ScriptedLLM([AIMessage(content="hi")]), "secret request", user_id="alice", thread_id="t1")
    denied = chat_turn(ScriptedLLM([AIMessage(content="x")]), "peek", user_id="bob", thread_id="t1")
    assert denied["stop_reason"] == "thread_denied"
    fresh = ScriptedLLM([AIMessage(content="ok")])
    chat_turn(fresh, "new chat", user_id="alice", thread_id="t2")
    assert all("secret request" not in str(m.content) for m in fresh.received[0])


def test_memory_survives_a_restart_in_separate_processes(tmp_path):
    env = {"PYTHONPATH": os.pathsep.join(filter(None, [SRC, os.environ.get("PYTHONPATH", "")])),
           "SHOPBUDDY_DB": str(tmp_path / "x.db"), "PATH": ""}
    write = "import memory; print(memory.save_user_preference('alice', 'clothing_size', 'm'))"
    read = "import memory; print(memory.get_preferences('alice'))"
    subprocess.run([sys.executable, "-c", write], env=env, cwd=tmp_path, check=True, capture_output=True)
    out = subprocess.run([sys.executable, "-c", read], env=env, cwd=tmp_path, check=True, capture_output=True, text=True)
    assert "'clothing_size': 'M'" in out.stdout


def test_saved_history_is_trimmed_to_whole_turns():
    messages = []
    for i in range(12):
        messages += [HumanMessage(content=f"u{i}"), call("check_stock", {}, f"c{i}"),
                     ToolMessage(content="{}", tool_call_id=f"c{i}"), AIMessage(content=f"a{i}")]
    kept = memory.trim_messages(messages)
    assert kept[0].content == "u4" and sum(isinstance(m, HumanMessage) for m in kept) == 8
    assert isinstance(kept[1], AIMessage) and isinstance(kept[2], ToolMessage)      # call and result stay together


def test_execution_log_is_written_as_json_lines(isolated_state):
    chat_turn(ScriptedLLM([call("search_products", {"query": "roses"}), AIMessage(content="done")]),
              "find roses", user_id="alice", thread_id="t1")
    files = list((isolated_state / "logs").glob("*.jsonl"))
    assert len(files) == 1
    events = [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]
    assert [e["event"] for e in events][0] == "start" and events[-1]["event"] == "stop"
    assert any(e["event"] == "tool_call" and e["tool"] == "search_products" for e in events)
    assert "api_key" not in files[0].read_text(encoding="utf-8").lower()


def test_empty_message_is_not_saved_or_logged(isolated_state):
    r = chat_turn(ScriptedLLM([]), "   ", user_id="alice", thread_id="t1")
    assert r["stop_reason"] == "empty_input" and not (isolated_state / "logs").exists()
