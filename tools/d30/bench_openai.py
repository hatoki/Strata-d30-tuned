#!/usr/bin/env python3
"""Speed check for any OpenAI-compatible server (llama.cpp behind llama-swap, or Strata), so both are measured the same way.

Each run sends two streamed requests at temperature 0 with thinking off:
  SHORT  a ~200-word answer (max 256 tokens): decode speed, tokens/s after the first token
  LONG   ~32,000 characters of docs/DETAILS.md to summarise (max 64 tokens): prompt speed, prompt tokens / time to first token
The medians of --runs runs go into one row of docs/d30/RESULTS.md. Standard library only.

  python3 tools/d30/bench_openai.py --url http://127.0.0.1:8081 --model qwen3.8-flash-next --label "baseline"
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHORT_PROMPT = "Explain how a heat pump works in about 200 words."
SHORT_MAX = 256
LONG_CHARS = 32000
LONG_SUFFIX = "\n\nSummarise the above in five bullet points."
LONG_MAX = 64
HEADER = ("| date | label | engine | SHORT decode tok/s | LONG prompt tok/s | notes |\n"
          "| --- | --- | --- | --- | --- | --- |\n")


@dataclass
class Result:
    prompt_tokens: int
    completion_tokens: int
    ttft_s: float
    prompt_tps: float
    decode_tps: float
    text: str
    exact: bool = True     # False: the server sent no usage, token counts are estimates
    thought: bool = False  # True: thinking tokens arrived (reasoning_content) although thinking was asked off


def measure(url: str, model: str, prompt: str, max_tokens: int, api_key: str = "", timeout: float = 3600,
            nonce: str = "") -> Result:
    # nonce: a per-run prefix, so a server's prompt cache (llama.cpp's cache_prompt, Strata's prefix cache) cannot
    # answer runs 2 and 3 from run 1 and report cached speed as prompt speed
    content = f"{nonce}\n{prompt}" if nonce else prompt
    body = {"model": model, "messages": [{"role": "user", "content": content}], "max_tokens": max_tokens,
            "temperature": 0, "stream": True, "stream_options": {"include_usage": True}, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    if api_key:
        req.add_header("Authorization", f"Bearer {api_key}")
    t0 = time.monotonic()
    t_first = t_last = None
    chunks, parts, usage, thought = 0, [], None, False
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            msg = json.loads(data)
            if msg.get("usage"):
                usage = msg["usage"]
            for ch in msg.get("choices") or []:
                delta = ch.get("delta") or {}
                piece = delta.get("content") or ""
                think = delta.get("reasoning_content") or delta.get("reasoning") or ""
                if think:
                    thought = True
                if piece or think:
                    now = time.monotonic()
                    t_first = t_first or now
                    t_last = now
                    chunks += 1
                    if piece:
                        parts.append(piece)
    if t_first is None:
        raise RuntimeError("the server streamed no content")
    exact = bool(usage and usage.get("completion_tokens"))
    completion = usage["completion_tokens"] if exact else chunks
    prompt_tokens = usage.get("prompt_tokens", 0) if exact else len(prompt) // 4
    ttft = t_first - t0
    span = t_last - t_first
    decode = (completion - 1) / span if completion > 1 and span > 0 else 0.0
    return Result(prompt_tokens, completion, ttft, prompt_tokens / ttft if ttft > 0 else 0.0, decode, "".join(parts), exact,
                  thought)


def append_row(path: str, label: str, short: list, long: list, engine: str = "", notes: str = "") -> None:
    dec = statistics.median(r.decode_tps for r in short)
    pre = statistics.median(r.prompt_tps for r in long)
    if not all(r.exact for r in short + long):
        notes = ("~ estimated token counts; " + notes).strip("; ")
    if any(r.thought for r in short + long):
        notes = ("thinking was on; " + notes).strip("; ")
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write("# D30 benchmark results\n\n" + HEADER)
        f.write(f"| {date.today().isoformat()} | {label} | {engine} | {dec:.1f} | {pre:.0f} | {notes} |\n")


def long_prompt() -> str:
    with open(os.path.join(ROOT, "docs", "DETAILS.md"), encoding="utf-8") as f:
        return f.read()[:LONG_CHARS] + LONG_SUFFIX


def _engine_id() -> str:
    try:
        return subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="server address, e.g. http://127.0.0.1:8081 (llama-swap)")
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True, help="what this run is, e.g. 'IQ2_XS pool-workers 20'")
    ap.add_argument("--api-key-env", default="", help="name of the environment variable that holds the API key")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--results", default=os.path.join(ROOT, "docs", "d30", "RESULTS.md"))
    ap.add_argument("--answers", default="", help="folder to save the answers of the first run (quality check)")
    ap.add_argument("--engine", default="", help="engine label for the row (default: this checkout's commit)")
    ap.add_argument("--notes", default="")
    a = ap.parse_args(argv)
    key = os.environ.get(a.api_key_env, "") if a.api_key_env else ""
    lp = long_prompt()
    short, long = [], []
    stamp = time.strftime("%H%M%S")
    for i in range(a.runs):
        # SHORT goes first, so llama-swap's model start lands on its first-token time, which no column uses
        s = measure(a.url, a.model, SHORT_PROMPT, SHORT_MAX, key, nonce=f"[run {stamp}-{i}]")
        l = measure(a.url, a.model, lp, LONG_MAX, key, nonce=f"[run {stamp}-{i}]")
        short.append(s)
        long.append(l)
        print(f"run {i + 1}: decode {s.decode_tps:.1f} tok/s, prompt {l.prompt_tps:.0f} tok/s "
              f"({l.prompt_tokens} tokens in {l.ttft_s:.1f} s)", flush=True)
        if i == 0 and a.answers:
            os.makedirs(a.answers, exist_ok=True)
            for name, r in (("short.md", s), ("long.md", l)):
                with open(os.path.join(a.answers, name), "w", encoding="utf-8") as f:
                    f.write(r.text + "\n")
    append_row(a.results, a.label, short, long, engine=a.engine or _engine_id(), notes=a.notes)
    print(f"row added to {a.results}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
