#include "cli/commands.hpp"
#include "core/json_lite.hpp"
#include "core/version.hpp"
#include "platform/paths.hpp"
#include "platform/tools_launcher.hpp"

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string_view>

namespace {

namespace fs = std::filesystem;
constexpr auto kTemplate = "devkit/template";

// 安装清单提供构建提交。开发和便携布局未携带该清单时不推断源码版本。
std::string installed_revision(const fs::path& file) {
    std::ifstream input(file, std::ios::binary);
    char data[4096];
    input.read(data, sizeof data);
    if (!input.eof()) return {};
    phos::json::Object manifest;
    std::string error;
    if (!manifest.parse(std::string_view(data, static_cast<size_t>(input.gcount())), error)) return {};
    const auto revision = manifest.str("revision");
    if (revision.size() < 7 || revision.size() > 64 ||
        revision.find_first_not_of("0123456789abcdef") != std::string::npos) return {};
    return revision;
}

// 只探测首字节，不执行播放器或加载 Lua。缺少 SDK 时也能单独运行 CLI。
std::string_view probe(const fs::path& file) {
    std::error_code ec;
    const auto status = fs::status(file, ec);
    if (status.type() == fs::file_type::not_found) return "missing";
    if (ec) return "unreadable";
    if (!fs::is_regular_file(status)) return "not_file";
    std::ifstream stream(file, std::ios::binary);
    char first;
    if (stream.get(first)) return "ok";
    return stream.eof() ? "empty" : "unreadable";
}

int doctor(bool json) {
    using phos::json::Value;
    const auto paths = phos::platform::desktop_paths();
    const auto& root = paths.bin;
    const auto kit = paths.sdk / kTemplate;
    auto report = Value::of_object();
    report.members["version"] = Value::of_text(phos::kVersion);
    report.members["phos_api"] = Value::of_integer(phos::kPhosApiVersion);
    report.members["root"] = Value::of_text(root.u8string());
    report.members["sdk"] = Value::of_text(paths.sdk.u8string());
    report.members["content"] = Value::of_text(paths.content.u8string());
    auto checks = Value::of_array();
    bool ok = true;
    if (!json) std::printf("PHOSPHOR CLI %s (API %d)\n", phos::kVersion, phos::kPhosApiVersion);
    const auto check = [&](const char* id, const fs::path& file) {
        const auto status = root.is_absolute() ? probe(file) : "unknown_root";
        const auto path = file.lexically_normal().u8string();
        if (status != "ok") ok = false;
        if (!json) {
            std::printf("%-12s %s\n", status.data(), path.c_str());
            return;
        }
        auto item = Value::of_object();
        item.members["id"] = Value::of_text(id);
        item.members["path"] = Value::of_text(path);
        item.members["status"] = Value::of_text(std::string(status));
        checks.items.push_back(std::move(item));
    };
#ifdef _WIN32
    check("player", root / "phosphor-player.exe");
#else
    check("player", root / "phosphor-player");
#endif
    check("api", paths.sdk / "devkit/phos.lua");
    check("manifest", kit / "manifest.lua");
    check("main", kit / "main.lua");
    check("game", kit / "game.lua");
    check("view", kit / "view.lua");
    check("panel", kit / "panel.lua");
    check("font", paths.content / "theme/font/default/font.ttf");
    check("font_cn", paths.content / "theme/font/default/font-cn.otf");
    if (paths.installed()) {
        check("version", paths.home / "version.json");
        const auto revision = installed_revision(paths.home / "version.json");
        if (!revision.empty()) {
            report.members["revision"] = Value::of_text(revision);
            if (!json) std::printf("Build %.12s\n", revision.c_str());
        }
        check("tools", paths.sdk / "runtime/phosphor-tools.exe");
        check("project", paths.sdk / "project/dev/phos.py");
        check("mcp", root / "phosphor-mcp.exe");
        check("editor", paths.home / "editor/phosphor-editor.exe");
        check("shell", paths.content / "phosphor-shell.exe");
        check("web", paths.sdk / "web/phosphor-web.js");
        check("wasm", paths.sdk / "web/phosphor-web.wasm");
        check("html", paths.sdk / "web/web_player.html");
        check("java", paths.sdk / "android/GameActivity.java");
        check("arm64", paths.sdk / "android/arm64-v8a/libphosphor-android.so");
        check("x64", paths.sdk / "android/x86_64/libphosphor-android.so");
        if (!ok && !json) std::puts("安装资源不完整，请在原目录重新运行 PHOSPHOR Setup 修复。");
    }
    report.members["checks"] = std::move(checks);
    report.members["ok"] = Value::of_boolean(ok);
    if (json) std::puts(report.dump().c_str());
    return ok ? 0 : 2;
}

} // namespace

int main(int argc, char** argv) {
    if (argc >= 2 && std::string_view(argv[1]) == "doctor") {
        if (argc == 2) return doctor(false);
        if (argc == 3 && std::string_view(argv[2]) == "--json") return doctor(true);
        std::fputs("Usage: phosphor-cli doctor [--json]\n", stderr);
        return 2;
    }
#ifdef _WIN32
    if (argc >= 2 && std::string_view(argv[1]) == "project")
        return phos::platform::run_tools(phos::platform::desktop_paths().home, L"");
#endif
    phos::CliOptions opts;
    if (auto err = phos::parse_cli(argc, argv, opts)) {
        if (*err == phos::kVersionRequest) {
            std::printf("PHOSPHOR CLI %s\n", phos::kVersion);
            return 0;
        }
        if (*err != phos::kHelpRequest) {
            std::fprintf(stderr, "%s\n", err->c_str());
            return 2;
        }
    }
    if (opts.create) {
        const auto root = phos::platform::desktop_paths().sdk;
        return phos::cli::run_create(opts, (root / kTemplate).string());
    }
    if (opts.check_cart) return phos::cli::run_check_cart(*opts.check_cart, opts.json);
    if (opts.pack) return phos::cli::run_pack(*opts.pack, opts.out.value_or(""), opts.json);
    std::puts("phosphor-cli --new <directory> [--id id] [--name title] [--author name]\n"
              "phosphor-cli --check-cart <directory|file.phos> [--json]\n"
              "phosphor-cli --pack <directory> --out <file.phos> [--json]\n"
              "phosphor-cli doctor [--json]\n"
              "phosphor-cli project --help (Setup)");
    return argc == 2 && (std::string(argv[1]) == "--help" || std::string(argv[1]) == "-h") ? 0 : 2;
}
