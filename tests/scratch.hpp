#pragma once

#include <filesystem>

/// 单元测试的落盘目录：项目内（运行时目录下的 tests-out/unit），不依赖 OS 临时目录。
/// 受限环境/只读 %TEMP% 下测试照样能跑，且崩溃残留可直接查看。
inline std::filesystem::path unit_scratch(const char* name = nullptr) {
    const std::filesystem::path dir = std::filesystem::path("tests-out") / "unit";
    std::error_code ec;
    std::filesystem::create_directories(dir, ec);
    return name ? dir / name : dir;
}
