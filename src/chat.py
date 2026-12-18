"""Terminal chat with the ShopBuddy agent.

Run:  python3 src/chat.py --user alice --thread chat1
The same --thread continues the same conversation after a restart. Preferences are saved per --user.
Every step is written to outputs/logs/<date>.jsonl. Type 'exit' to quit.
"""
import argparse
import json

from agent import chat_turn, make_agent_llm


def ask_user_approval(tool_name: str, args: dict) -> bool:
    """The program (not the model) asks the user before any action with a side effect."""
    print("\n--- Approval needed ---")
    print(f"Action: {tool_name}")
    print(json.dumps(args, ensure_ascii=False, indent=2))
    answer = input("Create this order draft? (yes/no): ").strip().lower()
    return answer in {"yes", "y", "да", "иә"}


def main():
    parser = argparse.ArgumentParser(description="ShopBuddy terminal chat")
    parser.add_argument("--user", default="demo-user", help="user id: letters, digits, - and _")
    parser.add_argument("--thread", default="main", help="conversation id")
    args = parser.parse_args()
    llm = make_agent_llm()
    print(f"ShopBuddy (fictional shops). user={args.user} thread={args.thread}. Type 'exit' to quit.")
    while True:
        try:
            text = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            break
        if text.strip().lower() in {"exit", "quit"}:
            break
        result = chat_turn(llm, text, user_id=args.user, thread_id=args.thread, approve=ask_user_approval)
        for step in result["trace"]:
            print(f"  [tool] {step['tool']}({json.dumps(step['args'], ensure_ascii=False)}) -> {step['result']}")
        print(f"\nShopBuddy: {result['answer']}")
        if result["stop_reason"] != "answered":
            print(f"  (stopped: {result['stop_reason']})")


if __name__ == "__main__":
    main()
