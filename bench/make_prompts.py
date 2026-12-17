#!/usr/bin/env python3
"""Cut prompts of given token lengths from text files: make_prompts.py tokenizer.json out.json files..."""
import json
import sys

from tokenizers import Tokenizer

LENGTHS = (512, 2048, 4096, 8192, 16384, 32768)
EACH = 2
DECODE = [
    "Write a Python class for an LRU cache with get, put and a size limit, with docstrings.",
    "Write a JavaScript function that parses a CSV string with quoted fields, and three test cases.",
    "Explain how a B-tree insert splits nodes, with an example.",
    "Prove that the square root of 3 is irrational.",
    "Write a friendly email asking a landlord to fix a leaking tap.",
    "Tell a short story about a lighthouse keeper who finds a message in a bottle.",
    "Return a JSON array of 12 fictional employees with name, age, role and city.",
    "用中文总结第一次世界大战的八个主要原因。",
]

tokenizer = Tokenizer.from_file(sys.argv[1])
text = "\n\n".join(open(name, encoding="utf-8").read() for name in sys.argv[3:])
ids = tokenizer.encode(text).ids
prefill = []
number = 0
for want in LENGTHS:
    for _ in range(EACH):
        start = number * 7919 % (len(ids) - want)
        number += 1
        piece = tokenizer.decode(ids[start:start + want])
        prefill.append({"want": want, "tokens": len(tokenizer.encode(piece).ids), "text": piece})
json.dump({"prefill": prefill, "decode": DECODE, "max_tokens": 512}, open(sys.argv[2], "w"), ensure_ascii=False)
print(len(ids), "tokens of text;", [p["tokens"] for p in prefill])
