# Against other engines

![Qwen4-35B-A3B on an M1 Max: this recipe against the unmodified port, llama.cpp and MLX](comparison.png)

M1 Max (32 GPU cores, 64 GB, 67 W charger), macOS 26.6.2, 17 December 2026, one engine at a time on the same
laptop, one request at a time. Each prompt starts with a fresh random tag, so nothing came from a cache.

Prompt processing, tok/s (median; 8 samples for this recipe from 4 runs, 4 from 2 runs for the others):

| Prompt tokens | This recipe | Splash M1 port, unmodified | llama.cpp, default | llama.cpp, `-b 2048 -ub 2048` | MLX |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 512 | 895 | 861 | 614 | 627 | 488 |
| 2,048 | 1,093 | 913 | 653 | 576 | 519 |
| 4,096 | 1,237 | 936 | 632 | 597 | 508 |
| 8,192 | 1,220 | 916 | 614 | 650 | 500 |
| 16,384 | 1,195 | 900 | 600 | 652 | 494 |
| 32,768 | 1,157 | 878 | 586 | 642 | 488 |
| **Writing, tok/s** | **102.9** | 102.2 | 45.5 | 45.7 | 44.6 |

So against llama.cpp this reads prompts 1.4 to 2 times as fast, against MLX 1.8 to 2.4 times, and writes about
2.3 times as fast as either.

## What was run

| Engine | Version | Weights |
| --- | --- | --- |
| This recipe | patches 01 to 11 on `9fbac1ee`, `serve.sh`'s settings | Unsloth UD-Q4_K_XL GGUF |
| Splash M1 port | `9fbac1ee`, no patches, no Neural Engine | the same GGUF |
| llama.cpp | release b13418 (macOS arm64 build), `-ngl 99 -c 65536 --parallel 1 --jinja` | the same GGUF |
| MLX | mlx-vlm 0.8.5 server (MLX 0.32.5) | `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` |

- These were the newest releases on the test day: llama.cpp b13418 was its latest build when it ran (the 15 builds
  after it that day change no Metal code), mlx-vlm 0.8.5 and MLX 0.32.5 the latest on PyPI. The desktop apps built on
  these engines (LM Studio, Ollama, oMLX) were not measured: each ships its own, usually older, build of them.
- Splash always writes with a draft model (Inco's DFlash2, speculative decoding that keeps the target's output
  distribution); it has no switch to turn it off. llama.cpp and MLX ran without a draft, as they do by default. The
  writing column is therefore engine plus draft, not kernels alone: the prompt columns are the like-for-like part.
- llama.cpp turns flash attention off for this model on Metal ("Flash Attention over K/V rows not supported"),
  even with `-fa on`: a run with `-fa on -b 2048 -ub 2048` logged the same and gave the same speeds (626 to 653
  tok/s, writing 44.8).
- mlx-vlm's own log agrees with the client-side timing (about 507 tok/s at 548 tokens).
- MLX's 4-bit is a different quantization from the GGUF (affine 4-bit, group 64, gates in 8-bit). Its quality
  was not compared here.
- Thinking was off for every engine; temperature 0; answers up to 512 tokens over 8 prompts (code, maths, an email,
  a story, JSON, Chinese prose).

## Reproduce

```sh
python3 bench/make_prompts.py tokenizer.json prompts.json splash/docs/*.md   # 12 prompts of 512 to 32,768 tokens
URL=http://127.0.0.1:8000 MODEL=<served name> python3 bench/compare.py prompts.json NAME >> all.jsonl
python3 bench/summarize.py all.jsonl
```

Set `SPLASH=1` for Splash (it takes `reasoning_effort: off`). Raw rows: `bench/results-20261217.jsonl`.
