#!/usr/bin/env bash
# 验证真实 ELF 符号和 C 消费方链接，再生成可下载的集成包。
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$root/scripts/ohos-env.sh"
if [[ $# -eq 0 ]]; then
  targets=(arm64 x86_64)
else
  targets=("$@")
fi
scratch=$(mktemp -d)
trap 'rm -f -- "$scratch/libconsumer.so"; rmdir -- "$scratch" 2>/dev/null || true; if [[ -n "${sdk_host_overlay:-}" ]]; then rm -- "$sdk_host_overlay/libxml2.so.16"; rmdir -- "$sdk_host_overlay"; fi' EXIT

for target in "${targets[@]}"; do
  case "$target" in
    arm64)
      abi=arm64-v8a
      goarch=arm64
      triple=aarch64-linux-ohos
      machine=AArch64
      core_target=openharmony/arm64
      ;;
    x86_64)
      abi=x86_64
      goarch=amd64
      triple=x86_64-linux-ohos
      machine=X86-64
      core_target=openharmony/amd64
      ;;
    *)
      echo "Unsupported OpenHarmony architecture: $target (expected arm64 or x86_64)" >&2
      exit 2
      ;;
  esac
  test -d "$sysroot/usr/lib/$triple"
  pkg="$root/dist/c-shared-$abi"
  rm -rf -- "$pkg"
  mkdir -p -- "$pkg/include" "$pkg/lib/$abi"
  lib="$pkg/lib/$abi/libgoohos.so"
  bash "$root/scripts/build-shared.sh" "$root/example/shared" "$lib" "$target"
  mv -- "${lib%.so}.h" "$pkg/include/"
  readelf -hW "$lib" | grep -E "Machine:.*${machine}"
  readelf -hW "$lib" | grep -E 'Type:.*DYN'
  readelf -dW "$lib" | grep -F '(SONAME)' | grep -F '[libgoohos.so]'
  readelf --dyn-syms -W "$lib" | awk '$7 != "UND" && $8 == "GoOhosAdd" { add=1 } $7 != "UND" && $8 == "GoOhosInterfaceCount" { net=1 } END { exit !(add && net) }'
  "$llvm/clang" --target="$triple" --sysroot="$sysroot" -fuse-ld=lld \
    -fPIC -shared -Wall -Werror -Wl,--no-undefined -I"$pkg/include" \
    "$root/example/consumer/consumer.c" -L"$(dirname -- "$lib")" -lgoohos -o "$scratch/libconsumer.so"
  readelf -dW "$scratch/libconsumer.so" | grep -F '(NEEDED)' | grep -F '[libgoohos.so]'
  cp -- "$root/LICENSE" "$root/PATENTS" "$pkg/"
  {
    echo "commit=$(git -C "$root" rev-parse HEAD)"
    echo "abi=$abi"
    echo "goarch=$goarch"
    echo "target=$core_target"
    "$OHOS_GO_ROOT/bin/go" version
    "$llvm/clang" --version
  } > "$pkg/BUILD.txt"
  (cd -- "$pkg"; sha256sum BUILD.txt LICENSE PATENTS include/libgoohos.h "lib/$abi/libgoohos.so" > SHA256SUMS)
done
