#!/usr/bin/env python3
"""Same prompts, any OpenAI-compatible server, timed from the client side.

    python3 bench/compare.py prompts.json NAME > results/NAME.jsonl

prompts.json comes from make_prompts.py. URL, MODEL and API_KEY come from the environment.
Prefill = prompt tokens / time to the first streamed token. Decode = tokens after the first / time from the
first token to the last. Every prompt starts with a fresh random tag, so no engine can reuse a cached prefix.
"""
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

URL = os.environ.get("URL", "http://127.0.0.1:8000")


def stream(body):
    headers = {"Content-Type": "application/json"}
    if os.environ.get("API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["API_KEY"]
    body = dict(body, stream=True, stream_options={"include_usage": True}, temperature=0,
                chat_template_kwargs={"enable_thinking": False})
    if os.environ.get("SPLASH"):
        body["reasoning_effort"] = "off"
    request = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(), headers)
    start = time.perf_counter()
    first = last = None
    chunks, usage, text = 0, None, []
    with urllib.request.urlopen(request, timeout=1800) as reply:
        for line in reply:
            line = line.strip()
            if not line.startswith(b"data:") or line == b"data: [DONE]":
                continue
            event = json.loads(line[5:])
            if event.get("usage"):
                usage = event["usage"]
            for choice in event.get("choices") or []:
                delta = choice.get("delta") or {}
                piece = (delta.get("content") or "") + (delta.get("reasoning_content") or "") + (delta.get("reasoning") or "")
                if piece:
                    now = time.perf_counter()
                    first = first or now
                    last = now
                    chunks += 1
                    text.append(piece)
    return start, first, last, chunks, usage, "".join(text)


def main():
    prompts = json.load(open(sys.argv[1]))
    name = sys.argv[2]
    model = os.environ.get("MODEL", "x")
    tag = random.randrange(10**9)
    for _ in range(120):  # a server that still loads its model answers 503
        try:
            stream({"model": model, "messages": [{"role": "user", "content": "Say hi."}], "max_tokens": 8})
            break
        except urllib.error.HTTPError as error:
            if error.code != 503:
                raise
            time.sleep(5)
    for number, item in enumerate(prompts["prefill"]):
        content = f"[{tag}-{number}] " + item["text"]
        start, first, last, chunks, usage, _ = stream(
            {"model": model, "messages": [{"role": "user", "content": content}], "max_tokens": 1})
        tokens = (usage or {}).get("prompt_tokens") or item["tokens"]
        print(json.dumps({"engine": name, "kind": "prefill", "want": item["want"], "prompt_tokens": tokens,
                          "ttft": first - start, "tok_s": tokens / (first - start)}), flush=True)
    for number, prompt in enumerate(prompts["decode"]):
        start, first, last, chunks, usage, text = stream(
            {"model": model, "messages": [{"role": "user", "content": f"[{tag}-d{number}] " + prompt}],
             "max_tokens": prompts["max_tokens"]})
        tokens = (usage or {}).get("completion_tokens") or chunks
        print(json.dumps({"engine": name, "kind": "decode", "n": number, "tokens": tokens, "chunks": chunks,
                          "seconds": last - first, "tok_s": (tokens - 1) / (last - first), "head": text[:80]}),
              flush=True)


if __name__ == "__main__":
    main()
