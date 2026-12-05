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

## Best settings so far

None measured yet.
