#include "cli/commands.hpp"
#include "core/json_lite.hpp"
#include "core/version.hpp"
#include "platform/paths.hpp"

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string_view>

namespace {

namespace fs = std::filesystem;
constexpr auto kTemplate = "devkit/template";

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
    const fs::path root(phos::platform::executable_dir());
    const auto kit = root / kTemplate;
    auto report = Value::of_object();
    report.members["version"] = Value::of_text(phos::kVersion);
    report.members["phos_api"] = Value::of_integer(phos::kPhosApiVersion);
    report.members["root"] = Value::of_text(root.u8string());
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
    check("player", root / "phosphor_player.exe");
#else
    check("player", root / "phosphor_player");
#endif
    check("api", root / "devkit/phos.lua");
    check("manifest", kit / "manifest.lua");
    check("main", kit / "main.lua");
    check("game", kit / "game.lua");
    check("view", kit / "view.lua");
    check("panel", kit / "panel.lua");
    check("font", root / "theme/font/default/font.ttf");
    check("font_cn", root / "theme/font/default/font-cn.otf");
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
        const auto root = std::filesystem::path(phos::platform::executable_dir());
        return phos::cli::run_create(opts, (root / kTemplate).string());
    }
    if (opts.check_cart) return phos::cli::run_check_cart(*opts.check_cart, opts.json);
    if (opts.pack) return phos::cli::run_pack(*opts.pack, opts.out.value_or(""), opts.json);
    std::puts("phosphor-cli --new <directory> [--id id] [--name title] [--author name]\n"
              "phosphor-cli --check-cart <directory|file.phos> [--json]\n"
              "phosphor-cli --pack <directory> --out <file.phos> [--json]\n"
              "phosphor-cli doctor [--json]");
    return argc == 2 && (std::string(argv[1]) == "--help" || std::string(argv[1]) == "-h") ? 0 : 2;
}
