#pragma once

#ifdef _WIN32
#include <windows.h>

#include <cstdio>
#include <filesystem>
#include <string>

namespace phos::platform {

// 保留原始命令行的引号和 Unicode 路径，stdio 管道直接交给共享工具进程。
inline int run_tools(const std::filesystem::path& home, const std::wstring& mode, bool window = false) {
    const auto tools = home / "sdk/runtime/phosphor-tools.exe";
    const wchar_t* tail = GetCommandLineW();
    bool quoted = false;
    while (*tail && (quoted || (*tail != L' ' && *tail != L'\t'))) {
        if (*tail == L'"') quoted = !quoted;
        ++tail;
    }
    std::wstring command = L"\"" + tools.wstring() + L"\" " + mode + tail;
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION child{};
    if (!home.is_absolute() || !CreateProcessW(tools.c_str(), command.data(), nullptr, nullptr,
            !window, window ? CREATE_NO_WINDOW : 0, nullptr, nullptr, &startup, &child)) {
        const auto error = L"无法启动共享开发工具，请在安装目录重新运行 Setup 修复。\n" + tools.wstring();
        if (window) MessageBoxW(nullptr, error.c_str(), L"PHOSPHOR", MB_ICONERROR);
        else std::fprintf(stderr, "PHOSPHOR SDK missing or inaccessible: %s. Run Setup to repair.\n",
                          tools.u8string().c_str());
        return 2;
    }
    CloseHandle(child.hThread);
    WaitForSingleObject(child.hProcess, INFINITE);
    DWORD code = 2;
    GetExitCodeProcess(child.hProcess, &code);
    CloseHandle(child.hProcess);
    return static_cast<int>(code);
}

} // namespace phos::platform
#endif
