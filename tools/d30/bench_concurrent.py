#!/usr/bin/env python3
"""Concurrency check for an OpenAI-compatible server: N requests started at the same moment.

Each of N threads sends the SHORT prompt of bench_openai.py (a ~200-word answer, max 256 tokens, temperature 0,
thinking off) with its own nonce, so no stream is served from another's prompt cache. Reported per round:
  per-stream decode tok/s   tokens/s after each stream's first token (median of the N streams)
  aggregate tok/s           all completion tokens / wall time from the common start to the last stream's end
  slowest first token       the longest wait before a stream's first token
The server needs N slots (llama-server --parallel N), or the extra requests wait in a queue and the numbers show it.
The median round of --runs rounds is printed as a Markdown row. Standard library only.

  python3 tools/d30/bench_concurrent.py --url http://127.0.0.1:8081 --model qwen4-35b-a3b-iq2 --streams 1 2 3
"""
import argparse
import os
import statistics
import sys
import threading
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bench_openai import SHORT_MAX, SHORT_PROMPT, measure  # noqa: E402


def one_round(url: str, model: str, n: int, api_key: str) -> dict:
    results, errors = [None] * n, []
    gate = threading.Barrier(n)

    def run(i: int) -> None:
        gate.wait()
        try:
            results[i] = measure(url, model, SHORT_PROMPT, SHORT_MAX, api_key, nonce=f"[{uuid.uuid4().hex[:8]}]")
        except Exception as e:  # report, do not hide
            errors.append(repr(e))

    threads = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    t0 = time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.monotonic() - t0
    if errors:
        raise RuntimeError("; ".join(errors))
    total = sum(r.completion_tokens for r in results)
    return {"per_stream": statistics.median(r.decode_tps for r in results),
            "aggregate": total / wall if wall > 0 else 0.0,
            "max_ttft": max(r.ttft_s for r in results),
            "tokens": total}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--streams", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--api-key-env", default="")
    args = ap.parse_args(argv)
    key = os.environ.get(args.api_key_env, "") if args.api_key_env else ""
    measure(args.url, args.model, "Say OK.", 4, key)  # warm-up: load the model and the first kernels
    print("| model | streams | per-stream decode tok/s | aggregate tok/s | slowest first token s |")
    print("| --- | --- | --- | --- | --- |")
    for n in args.streams:
        rounds = sorted((one_round(args.url, args.model, n, key) for _ in range(args.runs)),
                        key=lambda r: r["aggregate"])
        mid = rounds[len(rounds) // 2]
        print(f"| {args.model} | {n} | {mid['per_stream']:.1f} | {mid['aggregate']:.1f} | {mid['max_ttft']:.2f} |",
              flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
