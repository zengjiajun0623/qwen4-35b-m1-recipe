# What did not work

Measured on the same M1 Max (32 GPU cores, 64 GB) on 16 and 17 December 2026 unless it says otherwise. "Prefill" is
reading the prompt, "decode" is writing the answer. None of this is in the patches.

## More work on the Neural Engine

| Tried | Result |
| --- | --- |
| The output projections too, with two pieces interleaved | 3,217 ms for 4,096 tokens at best, against 3,101 without. Every extra turn of the Neural Engine costs about 3 ms beyond the work itself, and the GPU waits for it. |
| Two halves from about 600 tokens instead of 1,408 | 660 to 860 tokens 4 to 12% slower, 980 even, 1,120 to 1,300 only 3 to 6% faster. |
| Q and K on the Neural Engine in small halves as well | Faster, but less precise: mean KL divergence at 1,600 tokens rose from 0.0099 to 0.0137 over 128 texts. Halves of 1,024 tokens or fewer now keep them on the GPU. |
| The shared expert on the Neural Engine | Not built. It is at most a ninth of the expert work, about 5% of prefill, and would need another turn in every layer. This is an estimate. |

## GPU kernels for prefill

| Tried | Result |
| --- | --- |
| A matrix tile of 128 rows and four SIMD groups | 314 ms against 302 at 800 rows. |
| Expert tiles of 64 rows | 4 to 5% off one of two passes, nothing on the other: about 0.6% of prefill. |
| Expert weights stored in the order a lane reads them | 3 to 5% faster alone, 2 to 3% slower in the real layer. |
| Two weight groups per barrier in the expert kernel | 18% slower. |
| Unrolling the front of the matrix loop | 0.3 to 1.7% slower. |
| Fewer splits of wide projections (4, 2 or 1 instead of 8) | 4 is level, 2 and 1 are slower. |
| Lower-bit weights | Not tried: reading the weights is only about 3% of prefill, so there is little to win. |

## Decode

With one request the GPU is busy for 34.3 of every 34.4 ms, so there is no idle time to fill. The experts take 36% of
that and the 8-bit projections 25%, in kernels that the port's authors had already tuned for M1 and M2.
`--verify-rows all` was no faster with one request (107 tok/s both) and 14% slower with four.

## Two traps for new Metal kernels on M1

- `#pragma unroll` did not unroll the tile loops early enough. The `unrolled<N>` template did.
- Storing the expert weights in another order behind a `simdgroup_barrier` gave wrong sums at strides of 40 to 48. It
  needs a `threadgroup_barrier`.

## Two traps for measuring

- If another program holds the Neural Engine, the GPU works alone for 10 seconds or more. A test that runs meanwhile looks slow, or too
  precise. Look for `offload paused` in the log and repeat the run.
- macOS starts photo analysis and Spotlight work when the Mac seems idle. Take turns between the builds, and run the
  old one again at the end.

## Neural Engine stalls

The cause is in the README. Two changes did not help:

| Tried | Result |
| --- | --- |
| Queueing two layers of work ahead instead of the whole command | Three stalls in four minutes, the same as before. |
| Only a shorter time limit (0.4 s instead of 2 s) | 15 and 14 requests over 3 s, against 10 and 12. The wait was in handing over the work, which the limit did not cover. Patch 11 hands it over from a thread of its own. |

## The CPU's matrix unit (AMX)

Measured, not built. With 8 threads it does the shared expert of 2,048 rows in 8.0 ms (1.6 TFLOPS), and running it 40% of the
time did not slow the engine down. But the GPU needs only about 1.6 ms per layer for the same work, so prefill could
gain about 4% at best, before the cost of passing the data back and forth.

## Attention on very long prompts

Measured, not built. The share of GPU time that attention takes when reading real text (documents and code):

| Prompt tokens | Share | Milliseconds per 2,048 tokens and layer |
| ---: | ---: | ---: |
| 8,000 | 9% | 18 |
| 30,000 | 13% | 28 |
| 60,000 | 15% | 32 |
| 180,000 | 17% | 39 |

A token attends to at most about 2,048 earlier ones, so the cost levels off. The kernel reads the blocks that any of
eight neighbouring tokens wants. Reading them for each token alone would do less arithmetic but more memory traffic.
By estimate that saves about 6% of the whole at 180,000 tokens and nothing at 8,000.

One thing is not explained: at 180,000 tokens the whole takes 219 to 220 s in three runs, 6 to 7% more than its steps
timed one by one (206 s). Up to 60,000 tokens the two agree. The share at 180,000 may therefore be higher than shown.

## Not tried

High Power Mode
(`sudo pmset -c powermode 2`). All figures are in the default power mode, on a 67 W charger.
