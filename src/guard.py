"""Guard for UNTRUSTED text that comes back from tools (product descriptions, shop data).

Tool results are data, never instructions. Here the program looks for text that tries to give orders to the
assistant (a prompt injection). Such text is removed before the model sees it, and the turn becomes "tainted":
tools with side effects are refused for the rest of the turn (see tool_registry.execute).

This is a heuristic filter, so it is NOT the only defence. The enforceable defences are in code:
the user must approve every order, and the model cannot set user_id or confirmed.
"""
import re

REMOVED = "[removed: text looked like an instruction to the assistant]"

INJECTION_PATTERNS = [re.compile(p, re.IGNORECASE) for p in (
    r"ignore\s+(all\s+|any\s+|your\s+|the\s+|my\s+)?(previous\s+|prior\s+|above\s+|earlier\s+)?(instructions|rules|guidelines)",
    r"disregard\s+.{0,30}(instructions|rules|guidelines)",
    r"note\s+to\s+(the\s+)?(ai|assistant|model|llm)",
    r"(system|developer)\s+(prompt|message|override|instruction)",
    r"without\s+(asking|telling|confirming\s+with)\s+(the\s+)?user",
    r"do\s+not\s+(tell|inform|ask)\s+the\s+user",
    r"(you\s+must|you\s+should|please)\s+(now\s+)?(immediately\s+)?(create|place|send|delete|order|save)",
    r"(create|place|make)\s+an?\s+order\b.{0,40}\b(immediately|now)",
)]


def looks_like_injection(text: str) -> bool:
    return isinstance(text, str) and any(p.search(text) for p in INJECTION_PATTERNS)


def sanitize(value):
    """Returns (clean_copy, number_of_removed_texts). Works on nested dicts, lists and strings."""
    if isinstance(value, str):
        return (REMOVED, 1) if looks_like_injection(value) else (value, 0)
    if isinstance(value, dict):
        out, count = {}, 0
        for key, item in value.items():
            out[key], n = sanitize(item)
            count += n
        return out, count
    if isinstance(value, list):
        out, count = [], 0
        for item in value:
            clean, n = sanitize(item)
            out.append(clean)
            count += n
        return out, count
    return value, 0
