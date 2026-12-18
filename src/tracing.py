"""Execution log: one JSON line per observable step (model reply, tool call, adaptation, stop).

Only short summaries are written: the user goal, tool names, validated arguments, short results, stop reason.
Never API keys and never the model's private reasoning. Files: outputs/logs/YYYY-MM-DD.jsonl
(change the folder with the SHOPBUDDY_LOG_DIR environment variable).
"""
import json
import os
from datetime import datetime
from pathlib import Path

DEFAULT_LOG_DIR = Path(__file__).resolve().parents[1] / "outputs" / "logs"


def write_log(events: list, log_dir=None) -> Path:
    folder = Path(log_dir or os.environ.get("SHOPBUDDY_LOG_DIR") or DEFAULT_LOG_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now().strftime('%Y-%m-%d')}.jsonl"
    with path.open("a", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
    return path
