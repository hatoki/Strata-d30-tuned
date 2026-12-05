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

## Best settings so far

None measured yet.
