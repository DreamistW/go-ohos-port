#!/usr/bin/env bash
# 从调用者的 Go main package 生成同名 .so 和 .h。
set -euo pipefail

[[ $# == 2 || $# == 3 ]] || { echo "Usage: $0 <Go main package directory> <output/libname.so> [arm64|x86_64]" >&2; exit 2; }
scripts=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$scripts/ohos-env.sh"
: "${OHOS_GO_ROOT:?Set OHOS_GO_ROOT to the built Go toolchain directory}"
export GOROOT
GOROOT=$(cd -- "$OHOS_GO_ROOT" && pwd)
target_arch=${3:-arm64}
case "$target_arch" in
  arm64)
    goarch=arm64
    triple=aarch64-linux-ohos
    ;;
  x86_64)
    goarch=amd64
    triple=x86_64-linux-ohos
    ;;
  *)
    echo "Unsupported OpenHarmony architecture: $target_arch (expected arm64 or x86_64)" >&2
    exit 2
    ;;
esac
test -d "$sysroot/usr/lib/$triple"
output=$(realpath -m -- "$2")
soname=$(basename -- "$output")
[[ "$soname" =~ ^lib[a-zA-Z0-9_]+\.so$ ]] || { echo "Expected output name lib<name>.so" >&2; exit 2; }

export GOOS=openharmony GOARCH="$goarch" CGO_ENABLED=1 GOTOOLCHAIN=local GOENV=off
export CC="$llvm/clang" CXX="$llvm/clang++" AR="$llvm/llvm-ar"
export CGO_CPPFLAGS="--target=$triple --sysroot=$sysroot -D__MUSL__"
# 显式设置会覆盖 Go 默认的 "-O2 -g"，因此 release 构建需自带优化与 NDEBUG。
export CGO_CFLAGS="$CGO_CPPFLAGS -O2 -DNDEBUG"
export CGO_CXXFLAGS="$CGO_CFLAGS"
export CGO_LDFLAGS="--target=$triple --sysroot=$sysroot -fuse-ld=lld -Wl,-soname,$soname"
# cgo 将空格分隔的参数拆成多个字段，路径保持独立。
if [[ "$OHOS_SDK_NATIVE" == *[[:space:]]* ]]; then
  echo 'OHOS_SDK_NATIVE must not contain whitespace' >&2
  exit 2
fi
mkdir -p -- "$(dirname -- "$output")"
cd -- "$1"
"$GOROOT/bin/go" build -mod=readonly -trimpath -ldflags "-s -w" -buildmode=c-shared -o "$output" .
test -s "${output%.so}.h"
