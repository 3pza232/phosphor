#include "platform/tools_launcher.hpp"

int main() {
    std::wstring buffer(32768, L'\0');
    const auto length = GetModuleFileNameW(nullptr, buffer.data(), buffer.size());
    if (!length || length >= buffer.size()) return 2;
    buffer.resize(length);
    const auto dir = std::filesystem::path(buffer).parent_path();
#ifdef PHOS_EDITOR
    return phos::platform::run_tools(dir.parent_path(), L"editor", true);
#else
    // Setup 在用户目录登记固定入口。安装目录里的副本也能直接启动。
    auto home = dir.parent_path();
    if (dir.filename() != L"cli") {
        buffer.resize(32768);
        const auto n = GetPrivateProfileStringW(L"PHOSPHOR", L"Home", L"", buffer.data(),
                                                buffer.size(), (dir / "install.ini").c_str());
        buffer.resize(n);
        home = buffer;
    }
    return phos::platform::run_tools(home, L"mcp");
#endif
}
