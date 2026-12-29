#pragma once

#include <string>
#include <filesystem>

namespace phos::platform {

/// 当前可执行文件所在目录（末尾不带分隔符）。取不到时返回空串。
/// 用途：发行包"绿色免安装"的根目录判定——用户从桌面快捷方式/资源管理器启动时
/// 工作目录往往不是 exe 所在目录，内容包（theme/carts/devkit）应相对 exe 解析。
std::string executable_dir();

/// 安装目录由程序位置确定。便携 SDK 和导出游戏继续使用 EXE 同级资源。
struct DesktopPaths {
    std::filesystem::path bin, home, sdk, content;
    bool installed() const { return !home.empty(); }
    std::filesystem::path user_data() const;
};
DesktopPaths desktop_paths();

} // namespace phos::platform
