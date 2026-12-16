# D30 benchmark results

| date | label | engine | SHORT decode tok/s | LONG prompt tok/s | notes |
| --- | --- | --- | --- | --- | --- |
| 2026-12-05 | llama.cpp UD-Q3_K_XL n-cpu-moe 99 (baseline) | llama.cpp b12921-08dc1cea9 (Vulkan) | 9.0 | 29 | -t 20, -c 16384, AI_CPUS 0-39 |
| 2026-12-05 | Strata IQ2_XS defaults (9 workers socket 0, pcie_frac auto) | a05ed8475 | 54.0 | 831 |  |
| 2026-12-05 | pool-workers 19 (both sockets) | a05ed8475 | 57.3 | 835 | STRATA_SET=pool-workers=19 |
| 2026-12-05 | pool-workers 39 (both sockets + HT) | a05ed8475 | 44.9 | 834 | STRATA_SET=pool-workers=39 |
| 2026-12-05 | pool-workers 29 | a05ed8475 | 58.2 | 834 | STRATA_SET=pool-workers=29 |
| 2026-12-05 | container on socket 0 only, default 9 workers | a05ed8475 | 30.4 | 826 | INVALID: ran with 29 workers (pool-workers=29 saved in the preset from the run before) |
| 2026-12-05 | container on socket 0 only, 9 workers | a05ed8475 | 52.5 | 832 | STRATA_CPUS=0-9,20-29 STRATA_SET=pool-workers=9 |
| 2026-12-05 | 19 workers, pcie-frac 0 | a05ed8475 | 58.0 | 826 | STRATA_SET=pool-workers=19 pcie-frac=0 |
| 2026-12-05 | 19 workers, pcie-frac 0.15 | a05ed8475 | 57.9 | 836 | STRATA_SET=pool-workers=19 pcie-frac=0.15 |
| 2026-12-05 | 19 workers, pcie-frac 0.55 | a05ed8475 | 55.1 | 836 | STRATA_SET=pool-workers=19 pcie-frac=0.55 |
| 2026-12-05 | 19 workers, adapt-every 0 | a05ed8475 | 41.4 | 834 | STRATA_SET=pool-workers=19 pcie-frac=none adapt-every=0 |
| 2026-12-05 | 19 workers, adapt-every 1 | a05ed8475 | 57.4 | 839 | STRATA_SET=pool-workers=19 pcie-frac=none adapt-every=1 |
| 2026-12-05 | 19 workers, STRATA_HIP_PROMPT_F16=1 | a05ed8475 | 58.0 | 834 | STRATA_SET=pool-workers=19 adapt-every=none STRATA_HIP_PROMPT_F16=1 |
| 2026-12-05 | 19 workers, context 32k | a05ed8475 | 56.9 | 836 | STRATA_CONTEXT=32k STRATA_SET=pool-workers=19 STRATA_HIP_PROMPT_F16=unset |
| 2026-12-05 | Q2_0, 19 workers, 32k | a05ed8475 | 54.8 | 859 | STRATA_MODEL=Q2_0 STRATA_CONTEXT=32k STRATA_SET=pool-workers=19 STRATA_HIP_PROMPT_F16=unset |
| 2026-12-05 | IQ3_XXS, 19 workers, 32k | a05ed8475 | 45.3 | 776 | STRATA_MODEL=IQ3_XXS STRATA_CONTEXT=32k STRATA_SET=pool-workers=19 STRATA_HIP_PROMPT_F16=unset |
| 2026-12-05 | qwen3.8-27b (llama.cpp, comparison) | llama.cpp b12921-08dc1cea9 (Vulkan) | 25.5 | 325 | fully on GPU, -c 32768 |
| 2026-12-05 | gpt-oss-20b (llama.cpp, comparison) | llama.cpp b12921-08dc1cea9 (Vulkan) | 121.3 | 1619 | thinking was on; fully on GPU, -c 32768; always reasons (thinking switch ignored), reasoning tokens counted |
| 2026-12-05 | gemma-4-12b (llama.cpp, comparison) | llama.cpp b12921-08dc1cea9 (Vulkan) | 42.7 | 648 | fully on GPU, -c 32768 |
| 2026-12-05 | Q2_0, 19 workers, context 64k | a4c8440dd | 55.1 | 866 | STRATA_CONTEXT=64k |
| 2026-12-05 | Q2_0, 19 workers, context 128k | a4c8440dd | 53.3 | 862 | STRATA_CONTEXT=128k |
| 2026-12-05 | Inkling-2-Mini SQ-15, 32k, drafting auto (on) | bbfc661de | 28.6 | 188 |  |
| 2026-12-05 | Inkling-2-Mini SQ-15, 32k, draft=off | bbfc661de | 26.9 | 189 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 32k, drafting auto | bbfc661de | 53.3 | 208 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 32k, STRATA_HIP_RDNA2_MOE=1 | bbfc661de | 49.9 | 462 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 32k, STRATA_INK_MAX_PREFILL_CHUNK=2048 | bbfc661de | 53.7 | 209 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 32k, STRATA_HIPBLASLT=1 | bbfc661de | 53.7 | 208 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 32k, STRATA_HIP_RDNA2_MOE=1 STRATA_INK_MAX_PREFILL_CHUNK=2048 | bbfc661de | 54.3 | 463 |  |
| 2026-12-05 | Inkling-2-Mini SQ-15, 32k, STRATA_HIP_RDNA2_MOE=1 | bbfc661de | 28.6 | 189 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 128k, STRATA_HIP_RDNA2_MOE=1 | bbfc661de | 53.4 | 462 |  |
| 2026-12-05 | Inkling-2-Mini SQ-10, 128k, STRATA_HIP_RDNA2_MOE=1, via llama-swap (d30-stack) | 4de7a5b0b | 53.0 | 463 |  |
| 2026-12-09 | Dolphin X1 Trinity Nano Q8_0, llama.cpp, 64K | llama.cpp (llama-swap) | 126.0 | 3157 | dphn/Dolphin-X1-Trinity-Nano-GGUF, -ngl 99 -c 65536 --temp 0.15 |
| 2026-12-14 | Qwen4-35B-A3B UD-IQ2_XS llama.cpp Vulkan b13235, --fit, 64k | llama.cpp b13235 | 72.4 | 1105 | per-layer embd table lazy in RAM |
| 2026-12-14 | Qwen4-35B-A3B UD-IQ3_XXS llama.cpp Vulkan b13235, --fit, 64k | llama.cpp b13235 | 29.4 | 413 | per-layer embd table lazy in RAM |
| 2026-12-14 | Qwen4-35B-A3B UD-IQ3_XXS llama.cpp Vulkan b13235, --fit -fitt 256, 16k | llama.cpp b13235 | 61.0 | 1085 | 24k/32k spill after run 1 (~30 tok/s); 64k default fit 29 tok/s |
| 2026-12-14 | Qwen4-35B-A3B UD-Q4_K_M llama.cpp Vulkan b13235, --fit, 64k | llama.cpp b13235 | 22.5 | 132 | default fit; experts partly in RAM |
| 2026-12-15 | Qwen4-35B-A3B UD-Q4_K_M llama.cpp Vulkan b13235, -ngl 99 --n-cpu-moe 14, 16k | llama.cpp b13235 | 23.3 | 161 | 2 runs (sweep); n-cpu-moe 18: 21.3/133; -fitt 256 16k: 19.7-25.9/54 |
| 2026-12-15 | Qwen4-35B-A3B UD-IQ3_XXS Strata q4_lite 0.1.74.2, 64k, MTP spec 3 (Terminal default) | 47f3a53f6 | 84.2 | 872 | via llama-swap; drafting=off ignored |
| 2026-12-15 | Qwen4-35B-A3B UD-Q4_K_XL Strata q4_lite 0.1.74.2, 64k, MTP spec 3 (Terminal default) | 47f3a53f6 | 78.7 | 1514 | via llama-swap; drafting=off ignored |
| 2026-12-15 | Qwen4-35B-A3B UD-Q4_K_XL Strata q4_lite 0.1.74.2, 128k, MTP spec 3 | 47f3a53f6 | 81.7 | 1515 | via llama-swap |
| 2026-12-15 | Qwen4-35B-A3B UD-Q4_K_XL Strata, d30-stack defaults (128k, 1 slot), via llama-swap | 47f3a53f6 | 72.5 | 1512 | final check |
| 2026-12-15 | Qwen4-35B-A3B UD-IQ2_XS llama.cpp b13235, 3 slots --kv-unified 64k, via llama-swap | llama.cpp b13235 | 70.7 | 1098 | final check |
| 2026-12-15 | Qwen4-35B-A3B UD-IQ2_XS llama.cpp b13235, 3 slots --kv-unified 64k, + mmproj-F16 (vision) | llama.cpp b13235 | 47.5 | 828 | picture reader on the GPU |
| 2026-12-15 | Qwen4-35B-A3B UD-IQ2_XS llama.cpp b13235, 3 slots 64k, + mmproj-F16 --no-mmproj-offload (vision on CPU) | llama.cpp b13235 | 72.4 | 1107 | 2 runs; a 1024x1024 photo reads in ~16 s on the CPU; reader on the GPU: 47.5 / 828 |
| 2026-12-16 | Qwen4-35B-A3B UD-Q4_K_XL Strata, 128k, + CPU picture reader (mmproj-BF16) | 46b053809 | 77.5 | 1499 | via llama-swap; photo 1024x1024 = ~330 prompt tokens |
| 2026-12-16 | Qwen4-35B-A3B UD-IQ2_XS llama.cpp b13235, 3 slots --kv-unified 128k, -fa on -ctk/-ctv q8_0, mmproj on CPU, via llama-swap | llama.cpp b13235 | 71.0 | — | tools/d30/bench_concurrent.py, median of 3: 3 streams 44.7 each / 110.3 total; 16-bit KV at 128k spilled (34.8 / 53.5); a 113,340-token prompt: 810 tok/s read, planted line found, 51 tok/s answer |
