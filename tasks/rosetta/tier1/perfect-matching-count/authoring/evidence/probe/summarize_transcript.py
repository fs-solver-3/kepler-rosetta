#!/usr/bin/env python3
"""Summarise a `claude -p --output-format stream-json --verbose` transcript:
every tool call in order (shell commands truncated), files written, and the
final result record. Usage: summarize_transcript.py <transcript.jsonl> [width=200]"""
import json
import sys

width = int(sys.argv[2]) if len(sys.argv) > 2 else 200
n_tool = 0
for line in open(sys.argv[1], errors="replace"):
    line = line.strip()
    if not line:
        continue
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    kind = ev.get("type")
    if kind == "assistant":
        for block in ev.get("message", {}).get("content", []):
            if block.get("type") == "tool_use":
                n_tool += 1
                inp = block.get("input", {})
                detail = inp.get("command") or inp.get("file_path") or inp.get("pattern") or ""
                extra = " [background]" if inp.get("run_in_background") else ""
                print(f"[{n_tool:3d}] {block.get('name')}{extra}: {str(detail)[:width]!r}")
            elif block.get("type") == "text" and block.get("text", "").strip():
                print(f"      text: {block['text'].strip()[:width]!r}")
    elif kind == "result":
        print("--- result ---")
        for key in ("subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd"):
            if key in ev:
                print(f"{key}: {ev[key]}")
        print(f"final: {str(ev.get('result', ''))[:1500]}")
