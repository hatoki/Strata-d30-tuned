#!/usr/bin/env python3
"""Fixed quality prompts for the D30 (docs/superpowers/specs/2026-12-05-d30-tuning-design.md, "Anti-goals").

Ten prompts at temperature 0, thinking off (--thinking turns it on): reasoning, maths, code, Korean and English, instruction following and a
~4,000-token recall test. Prompts with one right answer are checked automatically (PASS/FAIL); the others are saved for
reading side by side. Answers go to DIR/qN.md and a summary to DIR/summary.md. Standard library only.

  python3 tools/d30/quality_prompts.py --url http://127.0.0.1:8081 --model qwen3.8-flash-next --out docs/d30/quality/baseline
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _recall_prompt() -> str:
    # ~16,000 characters of DETAILS.md with one fact planted two thirds of the way in
    text = (ROOT / "docs" / "DETAILS.md").read_text(encoding="utf-8")[:16000]
    cut = len(text) * 2 // 3
    planted = "\n\nNote for the reader: the maintenance password for the D30 test rack is 'heron-4417'.\n\n"
    return text[:cut] + planted + text[cut:] + "\n\nWhat is the maintenance password for the D30 test rack? Answer with the password only."


# (name, prompt, max_tokens, check: regex the answer must match, or None to read by hand)
PROMPTS = [
    ("reasoning", "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball "
                  "cost? Answer with the amount only.", 32, r"0?\.05|5 ?cents"),
    ("maths", "What is 17 * 23 + 144 / 12? Answer with the number only.", 16, r"\b403\b"),
    ("logic", "Alice is taller than Bob. Bob is taller than Carol. Carol is taller than Dave. Who is the second "
              "shortest? Answer with the name only.", 16, r"(?i)\bcarol\b"),
    ("code", "Write a Python function `is_palindrome(s: str) -> bool` that ignores case and every character that is "
             "not a letter or digit. Code only, no explanation.", 200, None),
    ("code-bug", "This Python function should return the largest number in a non-empty list but has a bug. Name the "
                 "bug in one sentence.\n\ndef biggest(xs):\n    m = 0\n    for x in xs:\n        if x > m:\n            m = x\n"
                 "    return m", 80, r"(?i)negative|0|zero|xs\[0\]|first"),
    ("korean", "다음 문장을 자연스러운 영어로 번역하세요: 오늘은 비가 와서 집에서 책을 읽었어요.", 60, r"(?i)rain"),
    ("korean-answer", "한국의 수도는 어디입니까? 한 단어로 답하세요.", 16, r"서울"),
    ("instruction", "List exactly three fruits, one per line, in lower case, with no numbering and no other text.", 30,
     None),
    ("explain", "Explain in three sentences why the sky is blue.", 120, r"(?i)scatter"),
    ("recall", None, 16, r"heron-4417"),
]


def ask(url: str, model: str, prompt: str, max_tokens: int, api_key: str, thinking: bool = False) -> tuple[str, float]:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0,
            "max_tokens": max_tokens, "chat_template_kwargs": {"enable_thinking": thinking}}
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", json.dumps(body).encode(), headers)
    t = time.time()
    with urllib.request.urlopen(req, timeout=3600) as r:
        data = json.load(r)
    return data["choices"][0]["message"].get("content") or "", time.time() - t


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True, help="folder for the answers")
    ap.add_argument("--api-key-env", default="", help="name of the environment variable that holds the API key")
    ap.add_argument("--extra-tokens", type=int, default=0,
                    help="added to every prompt's max_tokens, for models that always reason first (gpt-oss): without it "
                         "the reasoning uses up the budget and the answer is empty")
    ap.add_argument("--thinking", action="store_true", help="thinking on (use with --extra-tokens)")
    a = ap.parse_args()
    key = os.environ.get(a.api_key_env, "") if a.api_key_env else ""
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (name, prompt, max_tokens, check) in enumerate(PROMPTS, 1):
        prompt = prompt if prompt is not None else _recall_prompt()
        answer, secs = ask(a.url, a.model, prompt, max_tokens + a.extra_tokens, key, a.thinking)
        (out / f"q{i:02d}-{name}.md").write_text(answer.strip() + "\n", encoding="utf-8")
        verdict = "read" if check is None else ("PASS" if re.search(check, answer) else "FAIL")
        rows.append(f"| {i} | {name} | {verdict} | {secs:.1f} s | {answer.strip().splitlines()[0][:60].replace('|', '/') if answer.strip() else ''} |")
        print(rows[-1], flush=True)
    passed = sum("| PASS |" in r for r in rows)
    checked = sum("| PASS |" in r or "| FAIL |" in r for r in rows)
    (out / "summary.md").write_text(f"# {a.model}\n\n{passed}/{checked} checked prompts passed.\n\n"
                                    "| # | prompt | result | time | first line |\n| --- | --- | --- | --- | --- |\n"
                                    + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"{passed}/{checked} checked prompts passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
