#include "platform/paths.hpp"

#include <filesystem>
#include <cstdlib>
#include <stdexcept>

#if defined(_WIN32)
#include <windows.h>
#else
#include <unistd.h>
#endif

namespace phos::platform {

std::string executable_dir() {
#if defined(_WIN32)
    std::wstring buffer(32768, L'\0');
    const DWORD length = GetModuleFileNameW(nullptr, buffer.data(),
                                            static_cast<DWORD>(buffer.size()));
    if (length == 0 || length >= buffer.size()) return {};
    buffer.resize(length);
    return std::filesystem::path(buffer).parent_path().string();
#else
    char buffer[4096];
    const ssize_t length = readlink("/proc/self/exe", buffer, sizeof(buffer) - 1);
    if (length <= 0) return {};
    buffer[length] = '\0';
    return std::filesystem::path(buffer).parent_path().string();
#endif
}

DesktopPaths desktop_paths() {
    namespace fs = std::filesystem;
    fs::path bin(executable_dir());
    const auto home = bin.parent_path();
    std::error_code ec;
    if ((bin.filename() == "cli" || bin.filename() == "shell") &&
        (fs::is_regular_file(home / "version.json", ec) ||
         fs::is_regular_file(home / "sdk/runtime/phosphor-tools.exe", ec)))
        return {bin, home, home / "sdk", home / "shell"};
    return {bin, {}, bin, bin};
}

std::filesystem::path DesktopPaths::user_data() const {
    if (!installed()) return {};
#ifdef _WIN32
    const auto* local = _wgetenv(L"LOCALAPPDATA");
#else
    const auto* local = std::getenv("LOCALAPPDATA");
#endif
    if (!local || !std::filesystem::path(local).is_absolute())
        throw std::runtime_error("LOCALAPPDATA unavailable");
    return std::filesystem::path(local) / "PHOSPHOR";
}

} // namespace phos::platform
