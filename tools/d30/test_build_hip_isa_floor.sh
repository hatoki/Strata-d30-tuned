#!/bin/bash
# Checks that tools/packaging/build_hip_linux.sh passes ISA_FLOOR to the engine configure (and drops STRATA_PORTABLE),
# and that the default (ISA_FLOOR unset) is unchanged. No ROCm or compiler needed: cmake is a stub that records its arguments.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/bin" "$TMP/rocm"
cat > "$TMP/bin/cmake" <<'EOF'
#!/bin/sh
echo "$*" >> "$CMAKE_ARGS_FILE"
if [ "$1" = "--build" ]; then mkdir -p "$2" && printf '#!/bin/sh\n' > "$2/strata" && chmod +x "$2/strata"; fi
exit 0
EOF
chmod +x "$TMP/bin/cmake"

engine_line() {  # $1: value for ISA_FLOOR ("" = unset); prints the engine configure line
  local args="$TMP/cmake-$2.args"; : > "$args"
  if [ -n "$1" ]; then
    env PATH="$TMP/bin:$PATH" CMAKE_ARGS_FILE="$args" ISA_FLOOR="$1" VARIANT=rx6000 ARCHS=gfx1030 HP="$TMP/rocm" \
      NO_PACKAGE=1 OUT="$TMP/out-$2" bash "$ROOT/tools/packaging/build_hip_linux.sh" > /dev/null 2>&1
  else
    env -u ISA_FLOOR PATH="$TMP/bin:$PATH" CMAKE_ARGS_FILE="$args" VARIANT=rx6000 ARCHS=gfx1030 HP="$TMP/rocm" \
      NO_PACKAGE=1 OUT="$TMP/out-$2" bash "$ROOT/tools/packaging/build_hip_linux.sh" > /dev/null 2>&1
  fi
  grep -m1 -- '-S engine ' "$args"
}

fail=0
line=$(engine_line avx floor)
case "$line" in *-DSTRATA_ISA_FLOOR=avx*) ;; *) echo "FAIL: ISA_FLOOR=avx not passed: $line"; fail=1 ;; esac
case "$line" in *-DSTRATA_PORTABLE=ON*) echo "FAIL: STRATA_PORTABLE=ON kept with ISA_FLOOR=avx: $line"; fail=1 ;; esac

line=$(engine_line "" default)
case "$line" in *-DSTRATA_PORTABLE=ON*) ;; *) echo "FAIL: default lost STRATA_PORTABLE=ON: $line"; fail=1 ;; esac
case "$line" in *STRATA_ISA_FLOOR*) echo "FAIL: default has STRATA_ISA_FLOOR: $line"; fail=1 ;; esac

[ "$fail" = 0 ] && echo PASS
exit $fail
