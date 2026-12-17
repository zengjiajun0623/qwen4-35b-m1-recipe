# Qwen4-35B-A3B on an M1 Max: a recipe

Run Qwen4-35B-A3B (Unsloth's UD-Q4_K_XL) on an M1 Max laptop with prompts processed at about **1,120 to 1,260 tokens
a second** and answers written at about **108**. Long prompts are read 24 to 31% faster than by the engine this starts
from, because the Neural Engine and the GPU work at the same time.

The engine is [Splash](https://github.com/incoai/splash) by Inco, in
[Erik Paperniuk's port to M1 and M2](https://github.com/paperniuk/splash). This repository holds eleven patches for that
port, the settings to run it with, the measurements, and [what did not work](docs/what-did-not-work.md). It is not an
official release of either project.

## Measurements

M1 Max (32 GPU cores, 64 GB, 67 W charger, default power mode), macOS 26.6.2, 17 December 2026. Both builds ran twice, taking turns, one request at a
time with nothing in the cache. "Before" is the M1/M2 port at commit `9fbac1ee`, "after" is this recipe. The figures
are the mean of the two runs, which differed by less than 3%.

| Prompt tokens | Before, tok/s | After, tok/s | Change |
| ---: | ---: | ---: | ---: |
| 658 | 835 | 906 | +8% |
| 1,420 | 952 | 1,132 | +19% |
| 1,991 | 904 | 1,124 | +24% |
| 2,670 | 953 | 1,202 | +26% |
| 4,093 | 963 | 1,263 | +31% |
| 9,398 | 932 | 1,187 | +27% |
| 15,420 | 910 | 1,191 | +31% |
| 29,690 | 886 | 1,146 | +29% |

Writing the answer did not get measurably faster: 106 tok/s before and 108 after over 16 varied prompts, and 177 in
total for both with four requests at once. Code and maths run at 130 to 180, prose and Chinese at 55 to 105, since
they accept fewer of the draft model's guesses.

Against other engines on the same laptop (details in [docs/comparison.md](docs/comparison.md)):

| | This recipe | llama.cpp b13418 | MLX (mlx-vlm 0.8.5) |
| --- | ---: | ---: | ---: |
| Prompt of 8,192 tokens, tok/s | 1,220 | 614 to 650 | 500 |
| Writing, tok/s | 103 | 46 | 45 |

Splash writes with its draft model; llama.cpp and MLX ran without one.

## What you need

- An M1 or M2 Mac with 64 GB of memory. Only an M1 Max with 64 GB was tested. The thresholds were set on that chip,
  so another one may want other values. On M3 and newer, use the
  [official Splash](https://github.com/incoai/splash), which does not need this.
- macOS 26.4 or newer, Xcode 26 or newer with the Metal toolchain (`xcodebuild -downloadComponent MetalToolchain`),
  and Python 3.12 to 3.14.
- About 45 GB of free disk space: 38 GB for the model, its draft and its vision part, the rest for the build.

## Install and run

```sh
git clone https://github.com/zengjiajun0623/qwen4-35b-m1-recipe
cd qwen4-35b-m1-recipe
./setup.sh      # gets the port, applies the patches, builds it
./serve.sh      # downloads the model the first time, then serves on http://127.0.0.1:8000
```

`setup.sh` checks that the patched source is exactly the one that was measured. `serve.sh` passes extra options on to
`splash serve`, for example `--port 9000`. It listens on this Mac only. Before you open it to a network, read the part
on API keys in `splash/docs/server.md`.

To see that the Neural Engine takes part, look for this line at the start:

```
Neural Engine mixer offload active: V/Q + gates + paired Q/K, fp16, 40 layers, min rows 1408
```

To measure your own Mac, with nothing else using the server:

```sh
python3 bench/speed.py splash/docs/internals.md splash/docs/server.md splash/docs/models.md
```

## How it works

Reading a prompt is mostly large matrix multiplications. The M1's GPU does them, while its Neural Engine usually sits
idle. [Pull request 142](https://github.com/paperniuk/splash/pull/142) moved part of each layer to the Neural Engine,
but the GPU then spent about a sixth of its time waiting for the result.

The main step here is to work on **two pieces of the prompt at once, one layer apart**. While the GPU runs a layer of
one piece, the Neural Engine prepares the next layer of the other, so neither waits. With the wait gone, the Neural
Engine has room for more of the work (the Q and K projections).

| Setting in `serve.sh` | What it does |
| --- | --- |
| `SPLASH_ANE_MIXER=1` | Part of each layer runs on the Neural Engine. Uses 1.9 GB more memory. |
| `SPLASH_ANE_MIXER_MIN_ROWS=1408` | Shorter prompts stay on the GPU, where they are faster. |
| `SPLASH_ANE_MIXER_PAIR=1` | Prompts past one 2,048-token piece run two pieces at once. |
| `SPLASH_ANE_MIXER_QK=1` | Moves Q and K as well, when two pieces run. |
| `SPLASH_ANE_MIXER_PAIR_ROWS=640` | Prompts of about 1,408 to 4,095 tokens run as two halves in the same way. |

## The patches

| Patch | By | What it does |
| --- | --- | --- |
| 01 | [@iansltx](https://github.com/iansltx), [#142](https://github.com/paperniuk/splash/pull/142) | Part of the prefill on the Neural Engine |
| 02 | [@nnthinh](https://github.com/nnthinh), [#164](https://github.com/paperniuk/splash/pull/164) | Faster recurrent-layer scan when reading |
| 03 | [@nnthinh](https://github.com/nnthinh), [#165](https://github.com/paperniuk/splash/pull/165) | Faster recurrent layers when writing |
| 04 | [@yeli19950109](https://github.com/yeli19950109), [#166](https://github.com/paperniuk/splash/pull/166) | Keeps the original order of a sum |
| 05 | this recipe | The change asked for in the review of #164 |
| 06 | this recipe | Two pieces at once; a stalled Neural Engine pauses and comes back instead of staying off |
| 07 | this recipe | A larger matrix tile: 8 to 9% off the kernel, about 2% off a whole prompt |
| 08 | this recipe | Whole pieces pair only after a minute without concurrent requests |
| 09 | this recipe | Q and K on the Neural Engine: 6 to 7% more on long prompts |
| 10 | this recipe | Mid-length prompts as two halves: 8 to 17% more |
| 11 | this recipe | When another program holds the Neural Engine, the GPU takes over after 0.4 s |

The four pull requests were open when this was made. If they are merged, the port will already hold patches 01 to 04.

## Is it as precise?

Nearly. The Neural Engine computes in 16-bit floats, so its part differs slightly from the GPU's, and an answer at
temperature 0 can take another wording. The next-token probabilities were compared with those of the same build on the
GPU alone, over documents and code (with `--weights auto`, which `serve.sh` does not use):

| Prompt tokens | Texts | Same most likely token | Mean KL divergence | Median |
| ---: | ---: | ---: | ---: | ---: |
| 1,600 | 128 | 124 | 0.0109 | 0.0017 |
| 2,700 | 128 | 124 | 0.0073 | 0.0005 |
| 3,600 and 5,200 | 64 | 63 | 0.0110 | 0.0008 |

Most of it comes with pull request 142: the steps added here showed no further loss that could be measured. No
benchmark of answer quality was run. For the GPU's own result, start with `SPLASH_ANE_MIXER=0` in `serve.sh`.

## Known limits

- **Several requests at once gain less.** Two whole pieces pair only when one request has had the engine to itself for
  a minute, so that a short request does not have to wait behind a long one.
- **Apple Intelligence can hold up a request.** See the next part. The answer is not affected.
- **`--verify-rows all` is not worth it.** It is no faster alone and 14% slower with four requests.

## Turn Apple Intelligence off if you can

On the M1 all programs share about 3.5 GB of address space on the Neural Engine. This engine takes 1.1 to 1.2 GB of
it. When macOS loads its own language model, for example to suggest replies to a message, that needs about 1 GB more.
If there is no room, Apple's driver keeps the Neural Engine locked for about three seconds at a time. This was read
from the system log: all seven stalls looked at came while Apple's model service was active, and five quiet periods
showed no such activity.

Patch 11 limits the damage. Here Apple's model was asked something about every 15 to 20 seconds, with prompts of
1,500 to 2,200 tokens, two runs of four minutes each:

| | Requests over 3 s | Slowest | Requests done |
| --- | ---: | ---: | ---: |
| Patches 01 to 10 | 12 and 12 | 14.1 and 11.7 s | 96 and 108 |
| With patch 11 | 5 and 5 | 4.5 and 4.3 s | 132 and 132 |
| GPU alone (one run) | 0 | 2.3 s | 135 |

The Neural Engine is tried again after 10 seconds, and after longer if it is still held. With nothing else using it,
speed and answers are the same as without the patch. Patch 11 does not stop Apple's model from loading. Switching off
Apple Intelligence (System Settings, Apple Intelligence & Siri) should remove this source, but that was not tested.

## Credits and license

Splash, its models and its draft models are by [Inco](https://github.com/incoai/splash). The port to M1 and M2 is by
[Erik Paperniuk](https://github.com/paperniuk/splash) and its contributors. The model is by Qwen, the quantized files
by [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF). The patches change files of Splash, which is under
the Apache License 2.0, and so is this repository ([LICENSE](LICENSE)). Splash's third-party notices come with the
source that `setup.sh` gets.

Patches 05 to 11, the scripts and this text were written with Claude Code.
