# Instructions for the Claude Code session on the D30

You're on the D30 (2x Xeon E5-2680 v2 with AVX + F16C but no AVX2/FMA/BMI2, 128GB DDR3, RX 6800 gfx1030, Ubuntu Server).
The Docker stack lives in ~/d30-stack (git repo hatoki/d30-stack). Read
docs/superpowers/specs/2026-12-05-d30-tuning-design.md and docs/superpowers/plans/2026-12-05-d30-phase0-1.md in this
repo (branch d30). Tasks 1-3 are already implemented. Your job is everything marked [D30]:

- Task 2 steps 4-5: build strata:d30 with tools/docker/Dockerfile.d30 (README in docs/d30/), then run the card check.
  If the pinned ROCm version is no longer on AMD's index, choose the nearest gfx103X-all version that exists and
  record it.
- Task 4: baseline the current llama.cpp Qwen3.8 entry with tools/d30/bench_openai.py.
- Task 5: add Strata to ~/d30-stack as the plan specifies. Put STRATA_API_KEY only in .env, and never commit .env or
  secrets.env.
- Task 6: the settings sweep. Ask Tom before changing the BIOS NUMA setting.

Fix build problems properly and record each decision in docs/d30/README.md. Commit and push results to d30 (fork) and
main (d30-stack). Stop and ask before anything destructive, like deleting volumes or models, or pruning images.
