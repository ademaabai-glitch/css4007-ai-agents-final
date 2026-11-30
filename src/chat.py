"""Terminal chat with the ShopBuddy agent.

Run:  python src/chat.py
Type 'exit' to quit. The conversation is kept only while the program runs (saving comes in Week 14).
"""
import json

from agent import make_agent_llm, run_turn


def ask_user_approval(tool_name: str, args: dict) -> bool:
    """The program (not the model) asks the user before any action with a side effect."""
    print("\n--- Approval needed ---")
    print(f"Action: {tool_name}")
    print(json.dumps(args, ensure_ascii=False, indent=2))
    answer = input("Create this order draft? (yes/no): ").strip().lower()
    return answer in {"yes", "y", "да", "иә"}


def main():
    llm = make_agent_llm()
    messages = []
    print("ShopBuddy (fictional shops). Type 'exit' to quit.")
    while True:
        try:
            text = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            break
        if text.strip().lower() in {"exit", "quit"}:
            break
        result = run_turn(llm, messages, text, approve=ask_user_approval)
        for step in result["trace"]:
            print(f"  [tool] {step['tool']}({json.dumps(step['args'], ensure_ascii=False)}) -> {step['result']}")
        print(f"\nShopBuddy: {result['answer']}")
        if result["stop_reason"] != "answered":
            print(f"  (stopped: {result['stop_reason']})")


if __name__ == "__main__":
    main()
