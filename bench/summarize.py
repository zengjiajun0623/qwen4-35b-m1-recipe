#!/usr/bin/env python3
"""Table from compare.py output: summarize.py all.jsonl. Arms named x, x2, x3 are runs of the same engine."""
import collections
import json
import re
import statistics
import sys

prefill = collections.defaultdict(list)
decode = collections.defaultdict(lambda: [0, 0.0])
runs = collections.defaultdict(lambda: collections.defaultdict(list))
for line in open(sys.argv[1]):
    row = json.loads(line)
    engine = re.sub(r"\d+$", "", row["engine"])
    if row["kind"] == "prefill":
        prefill[engine, row["want"]].append(row["tok_s"])
        runs[engine][row["engine"]].append(row["tok_s"])
    else:
        decode[engine][0] += row["tokens"] - 1
        decode[engine][1] += row["seconds"]
engines = sorted({e for e, _ in prefill}, key=lambda e: -statistics.median(prefill[e, 4096]))
lengths = sorted({w for _, w in prefill})
print("prompt tokens  " + "".join("%14s" % e for e in engines))
for want in lengths:
    print("%13d  " % want + "".join("%14.0f" % statistics.median(prefill[e, want]) for e in engines))
print("decode tok/s   " + "".join("%14.1f" % (decode[e][0] / decode[e][1]) for e in engines if decode[e][1]))
print("samples        " + "".join("%14d" % len(prefill[e, lengths[0]]) for e in engines))
