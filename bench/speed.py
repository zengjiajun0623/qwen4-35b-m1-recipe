#!/usr/bin/env python3
"""Prefill and decode speed of a running server, as the server itself times them.

    python3 bench/speed.py splash/docs/internals.md splash/docs/server.md splash/docs/models.md

The files are the text the prompts are cut from. URL (http://127.0.0.1:8000), MODEL (the server's first) and
API_KEY (none) come from the environment. Run it with nothing else using the server: a request beside another
one measures something else.
"""
import json
import os
import random
import statistics
import sys
import urllib.request

URL = os.environ.get("URL", "http://127.0.0.1:8000")
LENGTHS = (660, 1420, 2000, 2700, 4096, 9000, 16000, 30000)
EACH = 3
DECODE = [
    "Write a Python class for an LRU cache with get, put and a size limit, with docstrings.",
    "Write a JavaScript function that parses a CSV string with quoted fields, and three test cases.",
    "Explain how a B-tree insert splits nodes, with an example.",
    "Prove that the square root of 3 is irrational.",
    "Write a friendly email asking a landlord to fix a leaking tap.",
    "Tell a short story about a lighthouse keeper who finds a message in a bottle.",
    "Return a JSON array of 12 fictional employees with name, age, role and city.",
    "Summarize the causes of the First World War in eight bullet points.",
]


def call(path, body=None):
    headers = {"Content-Type": "application/json"}
    if os.environ.get("API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["API_KEY"]
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(URL + path, data, headers), timeout=900) as reply:
        return json.load(reply)


def main():
    text = "".join(open(name, encoding="utf-8").read() for name in sys.argv[1:])
    if len(text) < 6 * max(LENGTHS):
        sys.exit("give it more text: at least %d characters" % (6 * max(LENGTHS)))
    model = os.environ.get("MODEL") or call("/v1/models")["data"][0]["id"]
    tag = random.randrange(10**9)  # no prompt of an earlier run is in the cache

    def ask(prompt, most):
        return call("/v1/chat/completions", {"model": model, "messages": [{"role": "user", "content": prompt}],
                                             "max_tokens": most, "temperature": 0, "reasoning_effort": "off"})

    def cut(number, want):
        start, size = number * 9973 % (len(text) - 6 * want), want * 4
        for step in range(3):
            reply = ask(f"[{tag} {number} {step}] " + text[start:start + size], 1)
            if step < 2:
                size = int(size * want / reply["usage"]["prompt_tokens"])
        return reply

    ask("Say hi.", 16)
    print("prompt tokens   prefill tok/s (median of %d)" % EACH)
    number = 0
    for want in LENGTHS:
        speeds = []
        for _ in range(EACH):
            number += 1
            speeds.append(cut(number, want)["timings"]["prompt_per_second"])
        print("%13d   %.0f" % (want, statistics.median(speeds)), flush=True)
    tokens = seconds = 0
    for prompt in DECODE:
        reply = ask(prompt, 400)
        count = reply["usage"]["completion_tokens"]
        tokens, seconds = tokens + count, seconds + count / reply["timings"]["predicted_per_second"]
    print("decode: %.0f tok/s over %d answers" % (tokens / seconds, len(DECODE)))


if __name__ == "__main__":
    main()
