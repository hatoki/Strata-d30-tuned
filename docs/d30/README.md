# Strata on the D30

This branch (`d30`) builds Strata for one machine: a Lenovo ThinkStation D30 with two Xeon E5-2680 v2 CPUs (AVX and
F16C, no AVX2) and a Radeon RX 6800 (gfx1030). Released Strata engines need AVX2, so this one is built from source with
`ISA_FLOOR=avx`. Plan and results: `docs/superpowers/specs/2026-12-05-d30-tuning-design.md`, `docs/d30/RESULTS.md`.

## Build (on the D30, about 30-60 minutes)

```sh
docker build -t strata:d30 --build-arg STRATA_COMMIT=$(git rev-parse HEAD) -f tools/docker/Dockerfile.d30 .
```

## Check the card

```sh
docker run --rm --device /dev/kfd --device /dev/dri --group-add video \
  --group-add $(getent group render | cut -d: -f3) strata:d30 sh -c 'strata-device --list-devices && strata-device --selftest'
```

It should list the RX 6800 (gfx1030), pass the self-test and print no `Illegal instruction`.

## Run

In normal use the `strata` service in `hatoki/d30-stack` runs this image, and llama-swap starts and stops it. Settings are
the stock image's environment variables (`tools/docker/entrypoint.sh`): `FAMILY=qwen`, `MODEL=IQ2_XS`, `CONTEXT=16k`,
`VISION=off`, `API_KEY`, and `STRATA_SET` for engine settings.

## Benchmark

```sh
python3 tools/d30/bench_openai.py --url http://127.0.0.1:8081 --model qwen3.8-flash-next-strata \
  --api-key-env STRATA_API_KEY --label "what changed" --answers docs/d30/answers/<name>
```

## Decisions (build and serving)

- **ROCm:** the pinned TheRock wheel `7.13.0a20260515` (gfx103X-all) was still on AMD's index on 2026-12-05, so the
  Dockerfile keeps it. Newer 7.14 nightlies exist, but setup.py notes they time out on gfx103X.
- **Docker builder:** the D30 has no buildx, so the legacy builder is used. It runs every stage and does not accept
  `--progress`; the build command above works as written.
- **`strata-device` link fix:** `strata_core` (pinned.cu, the NUMA arena) calls `expert_layout()` from
  `strata_kernels_cpu`. Upstream added that library to `strata-load`'s link line but not to `strata-device`'s, so the
  card-check tool failed to link (`ld.lld: undefined symbol: strata::kernels::cpu::expert_layout()`). Fixed in
  `engine/cmake/strata_gpu_engine.cmake` for `strata-device` only; the `strata` engine's link line is unchanged.
- **Engine build time:** the engine itself compiles and packages in about 5 minutes on the D30 (40 threads), not 30-60.
- **d30-stack:** the `strata` service takes its model, context, cores and engine settings from `.env`
  (`STRATA_MODEL`, `STRATA_CONTEXT`, `STRATA_CPUS`, `STRATA_SET`), so the sweep changes Strata's cores without moving
  the other AI containers. Model files go in `/models/strata` (mounted at `/data/Strata-data/models`).
  llama-swap's `healthCheckTimeout` stays at its existing 3600 s, not 900: a first start downloads and tunes.
- **llama-swap reloads on config change** (`-watch-config`): saving `config.yaml` stops a model that is loading or
  downloading. Edit it only when nothing is loading.

## Sweep notes (2026-12-05, all numbers in RESULTS.md)

Measured with `tools/d30/bench_openai.py` through llama-swap, 3 runs each, medians. Run-to-run noise on decode is about
3 tok/s (the first run is lower while the expert cache warms), so differences under about 5% are not real.

- **Strata vs llama.cpp:** IQ2_XS with Strata's own defaults: 54.0 tok/s decode and 831 tok/s prompt, against 9.0 and 29
  for llama.cpp UD-Q3_K_XL (`--n-cpu-moe 99`). A ~9,800-token prompt takes 12 s instead of 340 s.
- **CPU workers:** 9 (default, socket 0) 54.0; 19 (all physical cores, both sockets) 57.3; 29: 58.2; 39 (with
  hyperthreads) 44.9. 19 and 29 are a tie; 19 leaves the hyperthreads free. The whole container on socket 0 with 9
  workers: 52.5, the same as the default. With interleaved RAM a second socket costs nothing extra.
- **`pcie-frac`** 0 / 0.15 / 0.55: 58.0 / 57.9 / 55.1. The engine's automatic value (0.34, adapted to ~0.6 while
  serving) is as good; leave it unset.
- **`adapt-every`** 0: 41.4 (a fixed expert cache is much slower); 1: 57.4, the same as the default 4.
- **`STRATA_HIP_PROMPT_F16=1`:** no change (834 vs 836 tok/s prompt).
- **Context 32k:** 56.9 vs 57.3 at 16k; costs 167 of ~7,750 expert-cache slots. Worth having.
- **Packs at 19 workers, 32k:** IQ2_XS 56.9 / 836, Q2_0 54.8 / 859, IQ3_XXS 45.3 / 776.
- **`--set` values are sticky.** They are saved in the preset and come back at the next start even when `STRATA_SET`
  no longer names them. Clear one with `KEY=none` (engine options) or `KEY=unset` (`STRATA_*` variables). One sweep run
  was invalid because of this; it is marked in RESULTS.md.

## Quality (tools/d30/quality_prompts.py, answers in docs/d30/quality/)

Ten fixed prompts, temperature 0, thinking off; eight are checked automatically.

| | checked prompts passed | wrong |
| --- | --- | --- |
| llama.cpp UD-Q3_K_XL (baseline) | 4/8 | bat-and-ball, arithmetic, ordering; refused the recall prompt ("cannot provide passwords") |
| Strata IQ2_XS | 5/8 | bat-and-ball, arithmetic, ordering |
| Strata Q2_0 | 7/8 | bat-and-ball |
| Strata IQ3_XXS | 6/8 | bat-and-ball, arithmetic |

No Strata pack answered worse than the baseline. The code and list prompts were correct for all four. One prompt
either way is within chance, so this shows "not worse", not a ranking. Thinking was off; with thinking on it was not
measured.

## Against the other models in the stack (llama.cpp, fully on the GPU, 32K context)

Same benchmark and prompts. gpt-oss always reasons: its decode speed counts reasoning tokens, and its quality run needed
`--extra-tokens 2048` (without it the reasoning used up the budget and every answer was empty).

| model | decode tok/s | prompt tok/s | quality prompts passed |
| --- | --- | --- | --- |
| gpt-oss-20b | 121.3 | 1619 | 8/8 (always reasons) |
| gemma-4-12b | 42.7 | 648 | 8/8 |
| qwen3.8-27b | 25.5 | 325 | 7/8 (arithmetic) |
| Strata Qwen3.8-Flash-Next Q2_0, 32K | 54.8 | 859 | 7/8 thinking off; **8/8 thinking on** |
| llama.cpp Qwen3.8-Flash-Next UD-Q3_K_XL | 9.0 | 29 | 4/8 thinking off |
| Dolphin X1 Trinity Nano Q8_0, 64K (added 2026-12-09) | 126.0 | 3157 | 6/8 with `--extra-tokens 512`; 3/8 without |

These ten prompts are easy for every model once it can think; they guard against a pack answering worse, and do not
rank the models' ability.

Dolphin X1 Trinity Nano (dphn's fine-tune of Arcee's Trinity-Nano, 6B MoE, about 1B active) has no thinking switch, but
it works step by step: with the prompts' normal limits it was cut off in the middle of three answers. With 512 extra
tokens those three were right. Both Korean prompts failed either way: the free-text one repeats one sentence until the
limit, and it named the capital of Korea as a made-up word. Its English answers (code, bug, explanation, recall) were
correct. Answers in `quality/dolphin-x1-trinity-nano-q8_0*`.

Removed from d30-stack the same day (Tom's choice): asked one question in Open WebUI, it used Open WebUI's built-in
tools to create eight scheduled automations, which started 56 chats in about six minutes. The automations and those
chats were deleted and the model's download removed.

## Settings in use (2026-12-05)

`STRATA_MODEL=Q2_0`, `STRATA_CONTEXT=128k`, `STRATA_SET=pool-workers=19` in d30-stack's `.env` (Tom's choice after the
sweep: Q2_0 ties IQ2_XS on speed and did a little better on the quality prompts). The IQ2_XS and IQ3_XXS packs were
deleted. Strata is one of three models in llama-swap (with gpt-oss-20b and gemma-4-12b), and Local Deep Research uses
it. Context went from 32k to 128k after an Open WebUI web-search chat sent a 34,845-token prompt, which Strata refused (it never truncates). Q2_0, 19 workers: 32k 54.8 / 859, 64k 55.1 / 866, 128k 53.3 / 862 tok/s (decode / prompt), expert cache 7,839 / 7,794 / 7,707 slots. A 72,941-token prompt at 128k: 74 s, the planted sentence found.

Not tested yet: BIOS NUMA mode (node interleaving off), Local Deep Research runs on Strata.

## Inkling-2-Mini (2026-12-05, measured, not in the stack)

Inkling-2-Mini runs on its own engine, `strata-inkling`, which the released packages build only for AVX2. Its CMake already
has the `STRATA_ISA_FLOOR=avx` path (for Ivy Bridge Xeons) and its HIP backend has an RDNA2 (gfx1030) path, so it builds
for this box without source changes.

- **Build:** `tools/d30/build_inkling.sh`, run in the D30 image's build stage (`strata:d30-build`, same ROCm wheel). About
  10 minutes. It gives a 278 MiB package under `components/shapes/inkling2/engine/`. To run it, mount that `shapes`
  folder at `/opt/strata/components/shapes` in `strata:d30` and set `FAMILY=inkling-2-mini`. The Terminal finds it
  ("Engine for Inkling-2-Mini 0.1.74-d30 (hip) is installed") and downloads no engine.
- **RUNPATH fix:** the HIP build leaves the build machine's ROCm folder in the program's RUNPATH, and `package_engine.py`
  refuses that. The script sets it to `$ORIGIN` with patchelf; the ROCm libraries are copied next to the program.
- **Card check:** `strata-inkling --version` and `--selfcheck` run on these CPUs with no `Illegal instruction`; the real
  check was loading and serving the model below.
- **Packs:** SQ-15 (14.3 GB) and SQ-10 (10.5 GB) from `strata-engine/Inkling-2-Mini-Strata` at the pinned commit, and the
  DFlash 2 drafter; SHA-256 checked against `terminal/strata_control/inkling_family.py`. In `/models/strata/inkling-2-mini`.

Measured with `tools/d30/bench_openai.py` against the Strata server (port 8095, a separate test container), 3 runs,
medians, same as every row in RESULTS.md. Decode varies by about 5 tok/s run to run (the drafter adapts).

| Inkling-2-Mini | decode tok/s | prompt tok/s | quality prompts passed |
| --- | --- | --- | --- |
| SQ-15, 32k (drafting on) | 28.6 | 188 | 7/8 (arithmetic) |
| SQ-15, 32k, drafting off | 26.9 | 189 | |
| SQ-10, 32k (drafting on) | 53.3 | 208 | 6/8 (arithmetic; logic answered "CarolCarol") |
| SQ-10, 32k, `STRATA_HIP_RDNA2_MOE=1` | 49.9 | **462** | same answers, word for word |
| SQ-10, 128k, `STRATA_HIP_RDNA2_MOE=1` | 53.4 | 462 | 7/8 with thinking on (refused the recall prompt: "I can't provide that password") |
| gemma-4-12b (for comparison) | 42.7 | 648 | 8/8 |
| Strata Qwen3.8-Flash-Next Q2_0, 32K | 54.8 | 859 | 7/8 thinking off, 8/8 thinking on |

- **SQ-15 does not fit:** Strata puts 2.4 GB of its experts in system RAM (`--ram-experts-gb 2.40`), and the drafter
  barely helps (+6%). SQ-10 fits on the card with the drafter.
- **`STRATA_HIP_RDNA2_MOE=1`** (tiled expert kernels for batches of 96+ tokens, off by default) more than doubles prompt
  reading on SQ-10: a 10,294-token prompt takes 22 s instead of 49 s. The ten quality answers were the same with and
  without it. It did nothing for SQ-15. `STRATA_INK_MAX_PREFILL_CHUNK=2048` and `STRATA_HIPBLASLT=1` changed nothing.
- **Context:** 128k measured the same speed as 32k.
- **Against gemma-4-12b:** SQ-10 decodes faster (53 vs 43 tok/s) but reads prompts slower (462 vs 648) and missed two of
  the checked prompts with thinking off, where gemma missed none. Against Strata Qwen it is slower at reading and no
  faster at writing.

**In use (Tom's choice, 2026-12-05):** d30-stack serves it as a fourth llama-swap model, `inkling-2-mini-strata`, from
its own container (`strata-inkling`: `MODEL=SQ-10`, `CONTEXT=128k`, `STRATA_SET=STRATA_HIP_RDNA2_MOE=1`). The engine
package and the packs are in `/models/strata-inkling`. Through llama-swap: 53.0 tok/s decode, 463 tok/s prompt. Inkling
and Qwen each need the whole card, so llama-swap runs one at a time. Switching from Inkling to Qwen took 84 s.

## Qwen 4 (Qwen4-35B-A3B, 2026-12-14/15, measured, in the stack)

Qwen4-35B-A3B is a 35B mixture-of-experts model with about 3B active per token. Unsloth's GGUF comes in two files: the
model (part 1) and an 11.5 GB per-layer token table (part 2, the same bytes in every quant). The table stays in RAM in
both engines. Tested on llama.cpp (Vulkan, in llama-swap) and on Strata's q4_lite engine built for this box. Every row
is `tools/d30/bench_openai.py` through llama-swap, 3 runs, medians, unless marked. Concurrency is the new
`tools/d30/bench_concurrent.py` (N streams of the SHORT prompt started together, median of 3 rounds).

| Qwen4-35B-A3B | decode tok/s | prompt tok/s | quality prompts passed |
| --- | --- | --- | --- |
| llama.cpp UD-IQ2_XS (12.95 GB), 64k, all on the GPU | 72.4 | 1105 | 8/8 thinking on; 6/8 thinking off (maths, logic) |
| llama.cpp UD-IQ3_XXS (17.2 GB), 64k, `--fit` | 29.4 | 413 | |
| llama.cpp UD-IQ3_XXS, 16k, `-fitt 256` | 61.0 | 1085 | 8/8 thinking on |
| llama.cpp UD-Q4_K_M (23.7 GB), 16k, `--n-cpu-moe 14` (2 runs) | 23.3 | 161 | |
| **Strata UD-IQ3_XXS, 64k** | 84.2 | 872 | 8/8 thinking on |
| **Strata UD-Q4_K_XL (24.7 GB), 64k** | 78.7 | 1514 | 8/8 thinking on; 7/8 thinking off |
| **Strata UD-Q4_K_XL, 128k** | 81.7 | 1515 | |
| Strata Qwen3.8-Flash-Next Q2_0, 128k (for comparison) | 53.3 | 862 | 8/8 thinking on |

Concurrency (decode tok/s per stream / all streams together):

| | 1 stream | 2 streams | 3 streams |
| --- | --- | --- | --- |
| llama.cpp UD-IQ2_XS, `-np 3 --kv-unified`, 64k shared | 72 / 63 | 56 / 96 | 47 / **113** |
| llama.cpp UD-IQ2_XS, `-np 3`, 3 x 64k | 30 / 27 | 23 / 38 | 18 / 47 |
| Strata UD-IQ3_XXS, `PARALLEL=3`, 64k | 85 / 73 | 40 / 70 | 32 / 85 |
| Strata UD-Q4_K_XL, `PARALLEL=3`, 64k | 80 / 68 | 37 / 66 | 31 / 80 |

### Decisions

- **llama.cpp needed a newer build.** The llama-swap image had llama.cpp 12921, 48 commits before Qwen 4 support
  (merge 74e7f44). Rebuilt with `docker compose build --pull llama-swap`: build 13235 (6790357d4). The old image is kept
  as `local/llama-swap:vulkan-docker-20261205`. gemma-4-12b still loads and runs (38 tok/s on a short answer).
- **llama.cpp: only the 2-bit file fits the 16 GB card.** llama.cpp's own placement (`--fit`) keeps the per-layer table
  in RAM by itself (`--lazy-mode auto`: tensors over 4 GiB are read on demand), so no `-ot` rule was needed. The 3-bit
  file fits only at 16k context with a 256 MiB margin; at 24k and 32k the first request is fast and the next ones drop
  to about 30 tok/s (VRAM spills). A 128 MiB margin spills even at 32k. The 4-bit file must put experts in RAM, and the
  CPUs (no AVX2) make that slow: every split tried was 20-26 tok/s, the best `--n-cpu-moe 14`.
- **llama.cpp concurrency needs a shared context.** `-np 3 -c 196608` (64k per slot) filled the card and pushed weights to
  RAM: even one stream fell to 30 tok/s. `-np 3 --kv-unified -c 65536` (the three slots share 64k) keeps one stream at 72
  and gives 113 tok/s in total with three.
  128k shared (2026-12-16) fits only with 8-bit conversation memory (`-fa on -ctk q8_0 -ctv q8_0`): 71 alone, 110 in
  total with three; at 16-bit the 128k spilled (35 alone). A 113k-token prompt read at 810 tok/s and the planted line was found.
- **Strata's q4_lite engine** (it caches the experts used most on the GPU and streams the rest from RAM) is the fastest
  for one request with every file, and it is the only way the 4-bit file is fast here: 79-82 tok/s, 1,515 tok/s prompt,
  128k context at no cost. Decode varies by about 10 tok/s run to run (MTP drafting). The expert cache holds about 8,500
  of the 10,240 expert slots; the decode hit rate was 91-97%.
- **Strata with several requests** shares about the same 70-85 tok/s between them: it does not gain throughput here.
  For 2-3 users at once, llama.cpp's 2-bit entry is better.
- **Quality:** thinking off fails the maths or logic prompt on every build tried; with thinking on, every build passed
  8/8. Qwen 4's thinking is short (seconds), so it stays on.

### The Strata build

`tools/packaging/build_hip_linux.sh` in the D30 build image (`strata:d30-build`), about 10 minutes:

```sh
docker run --rm -v "$PWD":/src:ro -v ~/d30-qwen4-build:/out strata:d30-build bash -c '
  hp=$(/rocm/bin/rocm-sdk path --root); sp=$(/rocm/bin/python3 -c "import sysconfig; print(sysconfig.get_paths()[\"purelib\"])")
  PKGVER=0.1.74.2 SYMBOLS_DIR=/out/symbols VARIANT=rx6000 ARCHS=gfx1030 ISA_FLOOR=avx SHAPE=q4_lite SRC=/src \
  HP=$hp CORE=$sp/_rocm_sdk_core LIBW=$(ls -d $sp/_rocm_sdk_libraries_* | head -1) OUT=/out COMMIT=<commit> \
  bash /src/tools/packaging/build_hip_linux.sh'
```

- `SYMBOLS_DIR=/out/symbols`: the script keeps debug symbols in `<source>/symbols` by default, which fails on a
  read-only source mount.
- `PKGVER=0.1.74.2`: in this checkout (0.2.27) the `strata-q4-lite` program reports 0.1.74.2 while the script's default is
  0.1.74, and the script stops on the difference.
- The package (803 MiB) goes to `/models/strata-qwen4/engine/q4_lite/engine/`, mounted read-only at
  `/opt/strata/components/shapes` in d30-stack's `strata-qwen4` container (`FAMILY=qwen4-35b-a3b`,
  `STRATA_QWEN4_SHOW=1`, `MODEL=UD-Q4_K_XL`, `CONTEXT=128k`).
- **Keep the engine mount read-only.** On start the Terminal downloads the newest release engine for the shape (0.1.79)
  and tries to install it. The read-only mount stops that, and it says "Still using 0.1.74.2". A release engine is built
  for AVX2 and would not run on these CPUs.
- The model folder (`/models/strata-qwen4/models`, hard links to `/models/llm/qwen4`) must be writable: the first start
  writes the engine's trunk view (`trunk40-<quant>.gguf`), the expert profile and the MTP drafter (`mtp-rt`) there. Part 2
  is named `...UD-Q4_K_XL-00002-of-00002.gguf` for every quant (identical bytes; SHA-256 checked).
- `DRAFTING=off` is saved in the preset but the engine still starts with `--mtp ... --spec 3` (not investigated; MTP is
  what the measurements above ran with).
- Each fresh container re-checks the 24.7 GB file (a few minutes) before it loads.

Not tested: UD-IQ4_XS on Strata, `STRATA_HIP_RDNA2_MOE=1` on this engine, the Strata update to 0.2.30, vision.
