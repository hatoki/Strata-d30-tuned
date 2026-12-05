#!/bin/bash
# Build strata-inkling (Inkling-2-Mini's engine) for the D30: RX 6800 (gfx1030), CPUs without AVX2 (ISA_FLOOR=avx).
# Notes and measurements: docs/d30/README.md, "Inkling-2-Mini".
#
# Needs the build stage of the D30 image (it has ROCm from TheRock's wheels):
#   docker build --target engine-build -t strata:d30-build -f tools/docker/Dockerfile.d30 .
# Then, from the checkout:
#   docker run --rm -v "$PWD":/src:ro -v ~/d30-inkling-build:/out strata:d30-build bash /src/tools/d30/build_inkling.sh
#
# Result: /out/components/shapes/inkling2/engine/<package>/ - mount /out/components/shapes at /opt/strata/components/shapes
# in the strata:d30 container and run it with FAMILY=inkling-2-mini.
set -e
hp=$(/rocm/bin/rocm-sdk path --root)
sp=$(/rocm/bin/python3 -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
core="$sp/_rocm_sdk_core"; [ -d "$core" ] || core="$hp"
libw=$(ls -d "$sp"/_rocm_sdk_libraries_* | head -1)
export HIP_PLATFORM=amd HIP_COMPILER=clang HIP_RUNTIME=rocclr ROCM_PATH=$hp HIP_PATH=$hp
commit=$(git -c safe.directory=/src -C /src rev-parse HEAD 2>/dev/null || echo unknown)   # /src belongs to another user in the container
echo "HP=$hp CORE=$core LIBW=$libw commit=$commit"

cmake -G Ninja -S /src/engine -B /out/bi -DCMAKE_BUILD_TYPE=Release \
  -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DSTRATA_BUILD_TESTS=OFF \
  -DSTRATA_BUILD_INKLING=ON -DSTRATA_BUILD_HY4=OFF -DSTRATA_ISA_FLOOR=avx \
  -DCMAKE_HIP_ARCHITECTURES=gfx1030 -DSTRATA_HIP_ARCHS=gfx1030 \
  -DCMAKE_HIP_COMPILER=$hp/llvm/bin/clang++ -DCMAKE_HIP_COMPILER_ROCM_ROOT=$hp "-DCMAKE_PREFIX_PATH=$hp;$libw" \
  "-DCMAKE_HIP_FLAGS=--rocm-path=$hp --rocm-device-lib-path=$hp/lib/llvm/amdgcn/bitcode" \
  "-DCMAKE_EXE_LINKER_FLAGS=-Wl,-rpath,'\$ORIGIN' -Wl,--enable-new-dtags -Wl,--build-id=sha1" > /out/cfg-inkling.log 2>&1 \
  || { tail -40 /out/cfg-inkling.log; exit 1; }
cmake --build /out/bi --target strata-inkling -j "$(nproc)" > /out/build-inkling.log 2>&1 \
  || { grep -n -E 'error|undefined' /out/build-inkling.log | head -40; tail -20 /out/build-inkling.log; exit 1; }
exe=$(find /out/bi -name strata-inkling -type f -perm -u+x | head -1)

# stage: the program and the ROCm libraries it loads (as tools/packaging/build_hip_linux.sh does for the engine)
rm -rf /out/stage && mkdir -p /out/stage && cp "$exe" /out/stage/
# the HIP build leaves the ROCm folder of this build machine in RUNPATH; package_engine.py refuses that, so the
# program looks next to itself only (the libraries are copied there)
patchelf --set-rpath '$ORIGIN' /out/stage/strata-inkling
llvmsearch=(--search "$core/lib/llvm/lib")
lt="$core/lib/llvm/lib/$(uname -m)-unknown-linux-gnu"; [ -d "$lt" ] && llvmsearch+=(--search "$lt")
sysdeps=(); [ -d "$hp/lib/rocm_sysdeps/lib" ] && sysdeps=(--search "$hp/lib/rocm_sysdeps/lib")
python3 /src/tools/packaging/collect_libs.py --binary /out/stage/strata-inkling --search "$libw/lib" --search "$hp/lib" --search "$core/lib" \
  "${llvmsearch[@]}" "${sysdeps[@]}" --also 'libamd_comgr.so*' --also 'libhiprtc*.so*' --out /out/stage > /out/collect.log 2>&1 \
  || { tail -30 /out/collect.log; exit 1; }
LD_LIBRARY_PATH= /out/stage/strata-inkling --version

printf '{"version": "0.1.74-d30", "source": "d30 %s", "variant": "rx6000", "archs": ["gfx1030"], "shape": "inkling2"}\n' "$commit" > /out/stage/BUILD.json
rm -rf /out/components
(cd /src && python3 tools/packaging/package_engine.py --src /out/stage --backend hip --version 0.1.74-d30 \
  --out /out/components/shapes/inkling2/engine --arch gfx1030 --variant rx6000 --shape inkling2 --platform linux-x86_64 --build-id "$commit")
chmod -R a+rX /out
echo INKLING-BUILD-DONE
