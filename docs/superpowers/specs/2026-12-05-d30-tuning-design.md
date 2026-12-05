# Strata tuned for the D30: design

Status: draft for Tom's approval (2026-12-05). Branch: `d30`.

## Why

Tom runs a headless home server (Lenovo ThinkStation D30, Ubuntu Server) with a Docker stack that includes llama-swap and
Open WebUI, and he also reaches the LLM from his private Discord. Qwen3.8-Flash-Next runs on it through llama.cpp, but slowly. Strata is
built for exactly this case (a large mixture-of-experts model that does not fit in VRAM), and community forks show that
tuning one model to one machine pays off. The goal is the fastest Qwen3.8-Flash-Next this box can give, served like any
other model in the stack. Qwen4-35B-A3B follows once Qwen3.8 is done.

## Goals

- Qwen3.8-Flash-Next served by Strata on the D30, measurably faster than the current llama.cpp setup at the same answer
  quality.
- It runs as a container from `hatoki/d30-stack` and is selectable in Open WebUI and the Discord bot via llama-swap, which
  starts and stops it so the GPU is shared with the other models and ComfyUI.
- Every tuning decision is backed by a benchmark number on the D30, recorded in `docs/d30/RESULTS.md`.
- Later: Qwen4-35B-A3B on the same build.

## Non-goals

- Supporting any machine other than this D30.
- Upstreaming changes (welcome later, not a requirement).
- Training or fine-tuning (that is Unsloth's job).

## Anti-goals (a failure even if it is fast)

- Answers get worse. Strata is reported to favour experts that are already in VRAM; every speed change is checked against
  a fixed prompt set for answer quality, not just tokens/s.
- The media stack (Jellyfin, *arr, SABnzbd) becomes sluggish while the model runs.
- Secrets (API keys, Usenet/VPN credentials) end up in either repo.
- The fork drifts so far that upstream Strata updates can no longer be pulled in. Changes stay small and on the `d30` branch.

## The machine (measured 2026-12-05)

| Part | Fact | Consequence |
| --- | --- | --- |
| CPUs | 2x Xeon E5-2680 v2 (Ivy Bridge-EP), 20 cores / 40 threads | Strata's CPU expert pool has plenty of cores but slow ones |
| CPU features | AVX and F16C; **no AVX2, FMA or BMI2** | Engine must be built with `STRATA_ISA_FLOOR=avx`; no release package or ready-made image will run. Claude Code's native binary probably will not run either |
| RAM | 128 GB DDR3, shown to Linux as **one NUMA node** (BIOS memory interleaving on) | Every Qwen3.8 pack fits. Interleaved RAM spreads every access across both sockets; NUMA mode is a tuning experiment |
| GPU | RX 6800 16 GB (Navi 21, gfx1030) behind its own PCIe switch | Strata's `rx6000`/`rdna2` path; maintainers have not tested it on real hardware |
| GPU link | PCIe 3.0 x16 to the host (8 GT/s, "downgraded" is the slot's limit) | Expert transfers are bandwidth-bound; `--pcie-frac` matters |
| ROCm | `kfd: added device 1002:73bf`; the card requests PCIe atomics and gets them | ROCm compute works on this platform |
| Existing stack | `~/d30-stack`: Docker Compose, llama-swap (port 8081), Open WebUI, ComfyUI (ROCm), media apps; `AI_CPUS`/`SVC_CPUS` split cores by socket | Strata slots in as another GPU container on `AI_CPUS` |

## Approaches

1. **Stock Strata built for the D30, tuned by settings only.** Source build with existing switches, then sweep runtime
   settings. Fast to a first number, no code to maintain.
2. **Fork with D30-specific code changes.** NUMA-aware expert placement and worker pinning, F16C-aware CPU kernels,
   a gfx1030 rocBLAS table. Biggest ceiling, needs many benchmark rounds on the D30.
3. **Tune llama.cpp instead.** Cheapest; lowest ceiling; does not use Strata's expert caching.

**Picked: 1, then 2** (Tom, 2026-12-05). Phase 1 gives the baseline that decides which Phase 2 changes are worth making.

## Design

### Phase 0: baseline

Re-enable the commented-out `qwen3.8-flash-next` entry in `d30-stack/llama-swap/config.yaml`
(`unsloth/Qwen3.8-Flash-Next-GGUF:UD-Q3_K_XL`, `--n-cpu-moe 99`, `-c 16384`) and record decode tok/s, prompt tok/s on a
~8K-token prompt, and answers to the fixed prompt set. This is the number to beat.

### Phase 1: build and serve

- **Image:** a new `tools/docker/Dockerfile.d30` in this fork. Stage 1 compiles on a ROCm 7 dev image:
  `-DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DCMAKE_HIP_ARCHITECTURES=gfx1030 -DSTRATA_ISA_FLOOR=avx`, packaged as
  the `rdna2` variant. Stage 2 is the stock runtime image (`FLAVOR=hip`). It is built on the D30 itself
  (`docker compose build strata`), since the ISA floor and the GPU target are fixed to this box anyway.
- **Stack:** `d30-stack` gets a `strata` service (devices `/dev/kfd` + `/dev/dri`, render group, `memlock` unlimited,
  `cpuset: ${AI_CPUS}`, models on `/models`, API key from `.env`) and a llama-swap entry that starts and stops that
  container, so Open WebUI and Discord see it as one more model.
- **Model:** start with the ISTA-DASLab `IQ2_XS` pack (Strata's default recommendation); compare `Q2_0` and `IQ3_XXS`
  since 128 GB holds all of them.
- **Settings sweep**, one variable at a time, each with three runs (per `docs/BENCHMARK_PROTOCOL.md`):
  CPU worker count (10/20/30/40), cores on one socket vs both, BIOS NUMA on vs interleaved (with `numactl` binding when
  on), `--pcie-frac`, `--adapt-every`, expert cache size, `STRATA_HIP_PROMPT_F16=1`, context 16K vs 32K.

### Phase 2: code changes, only where Phase 1 shows the bottleneck

Candidates, in expected order of payoff:
1. A gfx1030 rocBLAS table made on this card with the existing `tune_rocblas` tool (no engine code change).
2. NUMA: pin CPU expert workers to one socket and place their expert rows in that socket's RAM, if NUMA mode wins in
   Phase 1.
3. CPU expert kernels that use F16C on top of the AVX floor (the `avx` floor assumes no F16C).

Each change is a separate commit on `d30`, measured before and after.

### Phase 3: Qwen4-35B-A3B

Follow `docs/QWEN4_35B.md` (written for CUDA on V100s) on the HIP build: the three GGUF conversions, a `q4_lite` engine
build, then the same benchmark and quality checks. Expect porting work first.

## How the work runs

Claude Code probably cannot run on the D30 (no AVX2/BMI2). The test loop is therefore Claude Code on Tom's PC working on
the D30 over SSH, or Tom running scripted benchmarks and pasting results. A script, `tools/d30/bench.sh`, runs one
configuration and appends a row to `docs/d30/RESULTS.md`, so either way works.

## Left to the builder

- Exact ROCm dev image tag and how the build stage feeds `package_engine.py`.
- How llama-swap (itself in a container) starts the Strata container: Docker socket and CLI in the llama-swap container
  with `cmd`/`cmdStop`, or another mechanism. The requirement is only that llama-swap can start and stop it on demand.
- The fixed prompt set for quality checks (about 10 prompts: reasoning, coding, Korean/English, long-context recall).
