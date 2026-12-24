# Go for OpenHarmony ARM64 and x86_64

基于 [golang/go](https://github.com/golang/go) 的社区移植，目标为 `GOOS=openharmony`、`GOARCH=arm64`（OpenHarmony `arm64-v8a`）和 `GOARCH=amd64`（OpenHarmony `x86_64`）。工具链在 Linux x86-64 上运行，使用 OpenHarmony Native SDK 将 Go `main` 包编译成 HarmonyOS 应用可链接的 C ABI 共享库。平台补丁延续既有社区适配并保留源文件中的版权声明。各发布版本使用的 Go 上游标签、提交和源码校验值记录在对应标签下的 [toolchain.lock.json](toolchain.lock.json)。`go-ohos-linux-amd64.tar.gz` 是下游 `vpn-cores` 构建 VPN 核心使用的工具链输入，同一份工具链提供 ARM64 与 x86_64 两个目标后端。

## 下载与集成

从 [Latest Release](https://github.com/DreamistW/go-ohos-port/releases/latest)（或预发布 Release）下载 `openharmony-arm64-c-shared.tar.gz` 与 `openharmony-x86_64-c-shared.tar.gz`。若同时下载全部归档和 `SHA256SUMS.txt`，可运行 `sha256sum -c SHA256SUMS.txt` 校验归档。共享库解包后也可运行 `sha256sum -c SHA256SUMS` 校验包内文件。下游必须固定 Release tag 与 `go-ohos-linux-amd64.tar.gz` 的 SHA-256，不得跟随 `latest`。

- `lib/arm64-v8a/libgoohos.so` 放入 HarmonyOS 项目的 `entry/libs/arm64-v8a/`。
- `lib/x86_64/libgoohos.so` 放入 HarmonyOS 项目的 `entry/libs/x86_64/`。
- `include/libgoohos.h` 放入 `entry/src/main/cpp/include/`，在 C/C++ 中包含并调用所需的导出函数。
- 在应用分发材料中保留随包提供的 `LICENSE` 和 `PATENTS`。

在 `entry/src/main/cpp/CMakeLists.txt` 添加以下配置，并将 `your_native_target` 替换为你的 CMake target；`${OHOS_ARCH}` 会分别展开为 `arm64-v8a` 或 `x86_64`。

```cmake
add_library(goohos SHARED IMPORTED)
set_target_properties(goohos PROPERTIES
    IMPORTED_LOCATION "${CMAKE_CURRENT_LIST_DIR}/../../../libs/${OHOS_ARCH}/libgoohos.so"
    INTERFACE_INCLUDE_DIRECTORIES "${CMAKE_CURRENT_LIST_DIR}/include")
target_link_libraries(your_native_target PRIVATE goohos)
```

示例导出 `GoOhosAdd` 和 `GoOhosInterfaceCount`。CI 使用 OpenHarmony 7.0（API 26）公共 Native SDK，分别检查 AArch64 和 X86-64 ELF、SONAME 和导出符号，并实际链接 C 调用方。CI 的覆盖范围是交叉编译和链接，设备上的加载及调用由消费项目验收。

## 构建自己的 Go 库

在 Linux x86-64 使用 Python 3.12+、GNU patch、GCC、binutils、curl 和 unzip。可从 [Latest Release](https://github.com/DreamistW/go-ohos-port/releases/latest) 下载 `go-ohos-linux-amd64.tar.gz`，解包后将 `OHOS_GO_ROOT` 指向其中的 `go`。也可从锁定的官方源码和 bootstrap 归档构建。

```bash
python3 scripts/prepare-toolchain.py "$PWD/.work/toolchain"
export OHOS_GO_ROOT="$PWD/.work/toolchain/go"

mkdir -p .work
bash scripts/fetch-native-sdk.sh "$PWD/.work/sdk"
export OHOS_SDK_NATIVE="$PWD/.work/sdk/native"

bash scripts/build-shared.sh /path/to/go-main-package "$PWD/dist-arm64/libexample.so" arm64
bash scripts/build-shared.sh /path/to/go-main-package "$PWD/dist-x86_64/libexample.so" x86_64
```

`OHOS_SDK_NATIVE` 也可以指向已安装的 Linux Native SDK，其目录应包含 `llvm/` 与同时覆盖 `aarch64-linux-ohos` 和 `x86_64-linux-ohos` 的 `sysroot/`，路径使用无空格的绝对路径。Go 包需为 `package main`，并通过 `import "C"` 和 `//export` 声明至少一个 C 入口。脚本生成同名 `.so` 和 `.h`，第三个参数缺省为 `arm64`。运行 `bash scripts/package-example.sh` 默认可复现两个 ABI 的示例包与链接验收，输出位于 `dist/c-shared-arm64-v8a` 和 `dist/c-shared-x86_64`；也可只传 `arm64` 或 `x86_64` 构建单个 ABI。

## 发布

Release 标题只显示 `Go X.Y.Z for OpenHarmony`，例如 `Go 1.27.5 for OpenHarmony`。版本取自该提交 `toolchain.lock.json` 的 `go_tag`。同一 Go 版本的不同修订共用标题，通过标签区分。

发布标签为 `goMAJOR.MINOR.PATCH-ohos.N`，预发布标签可附加 `-pre.M`（例如 `go1.27.5-ohos.2-pre.1`）。前缀必须与该提交 `toolchain.lock.json` 的 `go_tag` 一致。Go 1.27.5 首次按新格式发布为 `go1.27.5-ohos.1`，同版修订递增为 `go1.27.5-ohos.2`；升级到 Go 1.27.6 后从 `go1.27.6-ohos.1` 开始。推送正式标签后，GitHub Actions 构建并验收两种 ABI 的归档，再发布为 Latest Release；推送带 `-pre.M` 的标签则发布为 GitHub 预发布版本（Pre-release），不会替换 Latest Release。

历史标签 [v0.1.0](https://github.com/DreamistW/go-ohos-port/tree/v0.1.0) 对应 Go 1.27.3，[v0.2.0](https://github.com/DreamistW/go-ohos-port/tree/v0.2.0) 对应 Go 1.27.5。`v0.2.0` 的 Release 当前不可公开访问。需要 Go 1.27.5 时，请使用 [go1.27.5-ohos.1](https://github.com/DreamistW/go-ohos-port/releases/tag/go1.27.5-ohos.1) 并按该版本的清单更新锁定值。

`toolchain-manifest.json` 的 `version` 为完整发布标签（如 `v0.2.0` 或 `go1.27.5-ohos.1`），`goVersion` 为上游标签（两者均为 `go1.27.5`）。`goCommit` 和 `sourceCommit` 分别指向 Go 和本仓库提交。`sha256` 对应 `asset` 指定的 Linux 工具链归档，解包根目录为 `go/`。双 ABI 发布使用 `schema: 2` 并增加 `targets: ["openharmony/arm64", "openharmony/amd64"]`；历史发布保持 `schema: 1` 的单个 `target` 字段。

每日 UTC 04:27 自动检查锁定 Go 次版本的稳定补丁。也可在 `main` 上运行 `gh workflow run build.yml --ref main -f update_go=true`。默认手动运行、普通分支构建和 PR 不发布。自动升级需要 `GITHUB_TOKEN` 能写入候选分支、`main`、标签和 Release，无需 PR 权限；访问 GitHub API 时工作流传入 `GH_TOKEN`，本地运行也可设置该变量避免匿名共享出口限流。

1. `scripts/update-go.py` 对未变文件按锁定位置校验，对变化文件要求完整上下文唯一匹配，重建文件锁并独立重放。无新版时结束；上下文缺失或歧义时停止，跨次版本或不兼容变更需人工适配补丁和锁，再按正式标签流程发布。
2. 同一次工作流将候选提交推到独立的 `automation/go…` 分支，按 SHA 在干净环境重新下载、校验、零 fuzz 应用补丁并构建工具链，完成 API 26 ARM64 与 x86_64 共享库和 C 链接验收。
3. 校验归档后，确认候选是运行起点的直接子提交、远端 `main` 未变化，再原子快进 `main` 并按候选 Go 版本创建下一修订标签。使用同一批产物直接发布，不依赖机器人推送再触发工作流。主线前进、标签冲突或分支保护拒绝时停止，不强推。若推送成功后发布中断，可重跑失败的发布任务恢复。

## 许可证

本项目使用与 Go 相同的 BSD-3-Clause。上游许可与专利授权文本保存在 [LICENSE](LICENSE) 和 [PATENTS](PATENTS)。
