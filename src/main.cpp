#include "agent/cart_json.hpp"
#include "agent/cli.hpp"
#include "core/json_lite.hpp"
#include "cart/cart_scanner.hpp"
#include "cli/commands.hpp"
#include "app/app.hpp"
#include "core/log.hpp"
#include "platform/paths.hpp"
#include "core/version.hpp"
#include "devkit/api_check.hpp"
#include "devkit/check_packs.hpp"

#include <cstdio>
#include <filesystem>
#include <optional>
#include <string>

namespace {

/// DevKit 资源（模板/注解）：优先调用者 CWD，其次 exe 目录。
/// 这样从任意目录跑 --check-api/--new 都能找到随发行包分发的 devkit/，
/// 但开发仓库里仍然优先用当前工作树的那一份。
std::string devkit_path(const std::string& relative) {
    const auto paths = phos::platform::desktop_paths();
    if (paths.installed()) return (paths.sdk / relative).string();
    std::error_code ec;
    if (std::filesystem::is_regular_file(relative, ec) ||
        std::filesystem::is_directory(relative, ec))
        return relative;
    const std::string exe_dir = phos::platform::executable_dir();
    if (!exe_dir.empty()) {
        const std::filesystem::path candidate =
            std::filesystem::path(exe_dir) / relative;
        if (std::filesystem::exists(candidate, ec)) return candidate.string();
    }
    return relative;
}

bool has_content_root(const std::filesystem::path& dir) {
    std::error_code ec;
    return std::filesystem::is_directory(dir / "carts", ec) ||
           std::filesystem::is_directory(dir / "theme", ec);
}

/// 内容根：发行形态下双击 exe（CWD 常是桌面/快捷方式目录）也要能找到 carts/theme。
/// 规则（从窄到宽）：
///   1. --root 显式给出 → 以它为准；
///   2. CWD 本身是内容根（开发/工具目录）→ 不动；
///   3. exe 目录是内容根 → 切到 exe 目录（这正是"绿色免安装"要的行为）。
/// 只对**运行**模式生效：--scan/--pack/--new/--check-* 是开发命令，路径按调用者 CWD 解析。
void resolve_content_root(const std::optional<std::string>& forced) {
    namespace fs = std::filesystem;
    std::error_code ec;
    if (forced && !forced->empty()) {
        fs::current_path(*forced, ec);
        if (ec) std::fprintf(stderr, "WARN: cannot enter --root %s: %s\n", forced->c_str(),
                             ec.message().c_str());
        else phos::log::info("content root: " + *forced);
        return;
    }
    const auto paths = phos::platform::desktop_paths();
    if (paths.installed()) {
        fs::current_path(paths.content);
        return;
    }
    const fs::path cwd = fs::current_path(ec);
    if (ec || has_content_root(cwd)) return;
    const std::string exe_dir = phos::platform::executable_dir();
    if (exe_dir.empty()) return;
    const fs::path exed(exe_dir);
    if (!has_content_root(exed)) return;
    fs::current_path(exed, ec);
    if (!ec) phos::log::info("content root: " + exed.string() + " (exe dir)");
}

} // namespace

/// --scan：列出目录下的卡带（人读或 JSON）
static int run_scan(const std::string& dir, bool json) {
    auto carts = phos::scan_carts(dir);
    if (json) {
        // 字段集与控制通道共用一份实现（agent/cart_json.hpp）
        std::printf("{\"carts\":%s}\n", phos::cart_list_json(carts).c_str());
    } else {
        for (const auto& c : carts) {
            if (c.error.empty())
                std::printf("%-16s %-20s %s\n", c.id.c_str(), c.name.get(false).c_str(),
                            c.version.c_str());
            else
                std::printf("%-16s [损坏] %s\n", c.id.c_str(), c.error.c_str());
        }
    }
    return 0;
}

/// --check-packs：只读校验内容根下 theme/ 的全部内容包（不初始化窗口/音频，不写配置/存档）。
/// 有 error 时退出码 2（与 --check-cart 一致）；warning 只报告
static int run_check_packs(const std::string& root, bool json) {
    const phos::devkit::PackCheckResult result = phos::devkit::check_packs(root);
    const auto severity_name = [](phos::devkit::PackSeverity severity) -> const char* {
        return severity == phos::devkit::PackSeverity::error ? "error" : "warn";
    };

    if (json) {
        std::printf("{\"ok\":%s,\"packs\":%zu,\"errors\":%d,\"warnings\":%d,\"issues\":[",
                    result.ok() ? "true" : "false", result.count(), result.errors(),
                    result.warnings());
        bool first = true;
        for (const auto& pack : result.packs) {
            for (const auto& issue : pack.issues) {
                if (!first) std::printf(",");
                first = false;
                std::printf(
                    "{\"pack\":\"%s\",\"id\":\"%s\",\"dir\":\"%s\",\"severity\":\"%s\","
                    "\"message\":\"%s\"}",
                    pack.kind.c_str(), phos::json::escape(pack.id).c_str(),
                    phos::json::escape(pack.dir).c_str(), severity_name(issue.severity),
                    phos::json::escape(issue.message).c_str());
            }
        }
        std::printf("]}\n");
    } else {
        for (const auto& pack : result.packs) {
            if (pack.issues.empty()) continue;
            std::printf("[%s] %s\n", pack.kind.c_str(), pack.dir.c_str());
            for (const auto& issue : pack.issues)
                std::printf("  %-5s %s\n", severity_name(issue.severity), issue.message.c_str());
        }
        std::printf("checked %zu pack(s): %d error(s), %d warning(s)\n", result.count(),
                    result.errors(), result.warnings());
    }
    return result.ok() ? 0 : 2;
}

/// --check-api：校验注解文件与实装是否一致
static int run_check_api(const std::string& annotation_path, bool json) {
    const phos::devkit::ApiCheckResult result = phos::devkit::check_api(annotation_path);
    if (!result.error.empty()) {
        std::fprintf(stderr, "ERROR: %s\n", result.error.c_str());
        return 2;
    }

    if (json) {
        auto list = [](const std::vector<std::string>& items) {
            std::string out = "[";
            for (size_t i = 0; i < items.size(); ++i)
                out += (i ? "," : "") + phos::json::quote(items[i]);
            return out + "]";
        };
        std::printf("{\"ok\":%s,\"annotation\":\"%s\",\"implemented\":%d,\"documented\":%d,"
                    "\"undocumented\":%s,\"unimplemented\":%s}\n",
                    result.consistent() ? "true" : "false",
                    phos::json::escape(annotation_path).c_str(), result.implemented,
                    result.documented, list(result.undocumented).c_str(),
                    list(result.unimplemented).c_str());
    } else {
        std::printf("注解文件: %s（已注册 %d 项，注解里写了 %d 项）\n", annotation_path.c_str(),
                    result.implemented, result.documented);
        if (!result.undocumented.empty()) {
            std::printf("已实现但注解里没有：\n");
            for (const auto& name : result.undocumented)
                std::printf("  - %s\n", name.c_str());
        }
        if (!result.unimplemented.empty()) {
            std::printf("注解里写了但没实现：\n");
            for (const auto& name : result.unimplemented) std::printf("  - %s\n", name.c_str());
        }
        if (result.consistent()) std::printf("一致：OK\n");
    }
    return result.consistent() ? 0 : 2;
}

#ifdef _WIN32
#include <windows.h>

/// GUI 子系统下双击启动无控制台；从终端启动时附加父终端，保留 CLI 输出。
/// 任一输出已重定向时保留调用方的句柄。控制通道将 stdout 指向 NUL、stderr 指向日志。
static void attach_parent_console() {
    const auto redirected = [](DWORD stream) {
        HANDLE handle = GetStdHandle(stream);
        if (!handle || handle == INVALID_HANDLE_VALUE) return false;
        const DWORD type = GetFileType(handle);
        return type == FILE_TYPE_PIPE || type == FILE_TYPE_DISK;
    };
    if (redirected(STD_OUTPUT_HANDLE) || redirected(STD_ERROR_HANDLE)) return;
    if (AttachConsole(ATTACH_PARENT_PROCESS)) {
        std::freopen("CONOUT$", "w", stdout);
        std::freopen("CONOUT$", "w", stderr);
        std::freopen("CONIN$", "r", stdin);
    }
}
#else
static void attach_parent_console() {}
#endif

int main(int argc, char** argv) {
    attach_parent_console();

    phos::CliOptions opts;
    if (auto err = phos::parse_cli(argc, argv, opts)) {
        if (*err == phos::kVersionRequest) {
            std::printf("%s %s\n", phos::kProductName, phos::kVersion);
            return 0;
        }
        if (*err == phos::kHelpRequest) {
            std::printf(
                "PHOSPHOR %s  |  Lua 游戏机\n"
                "用法：phosphor-shell [选项]\n"
                "\n"
                "运行：\n"
                "  --cart <路径>        加载卡带目录或 .phos 文件\n"
                "  --headless           在无窗口模式下运行\n"
                "  --frames <N>         运行 N 个逻辑帧后退出\n"
                "  --seed <N>           指定随机种子\n"
                "  --start-stepping     配合 --headless --control 从第 0 帧等待单步命令\n"
                "  --control <端口>     启用本地 TCP 控制通道（NDJSON）\n"
                "\n"
                "输出：\n"
                "  --dump-screen        退出时输出屏幕文本\n"
                "  --dump-every <N>     每 N 帧输出一次屏幕文本\n"
                "  --screenshot <路径>  退出时保存 PNG 截图\n"
                "  --log <文件>         记录主机日志，包含时间戳和帧号\n"
                "\n"
                "路径：\n"
                "  --root <目录>        内容根目录（默认使用程序所在目录）\n"
                "  --save-dir <目录>    存档目录（默认 saves）\n"
                "  --config <文件>      配置文件（默认 config.json）\n"
                "  --recent <文件>      最近打开的卡带记录（默认 recent.txt）\n"
                "\n"
                "卡带开发：\n"
                "  --scan <目录>        列出目录中的卡带\n"
                "  --new <名称|目录>    从模板创建卡带（默认写入 carts/<名称>）\n"
                "  --id <标识>          新卡带 ID（默认使用目录名）\n"
                "  --name <标题>        新卡带标题（默认使用 ID）\n"
                "  --author <作者>      新卡带作者（默认沿用模板设置）\n"
                "  --pack <目录>        将卡带打包为 .phos 文件\n"
                "  --out <文件>         指定打包路径（默认卡带内 build/phos/<id>.phos）\n"
                "  --check-api          核对 devkit/phos.lua 与主机注册的 API\n"
                "  --check-cart <目录>  检查卡带清单、入口和脚本\n"
                "  --check-packs        校验 theme/ 下的内容包\n"
                "  --json               以 JSON 格式输出结果\n"
                "\n"
                "信息：\n"
                "  --version            显示版本号\n"
                "  --help, -h           显示帮助\n"
                "\n"
                "退出码：0 正常 | 1 参数错误 | 2 载入/校验失败 | 3 内部错误\n", phos::kVersion);
            return 0;
        }
        std::fprintf(stderr, "ERROR: %s\n(--help for usage)\n", err->c_str());
        return 1;
    }

    // 日志：所有命令（含 devkit）共用。落盘失败不致命——日志是辅助，不该挡住正事
    if (opts.log_file && !phos::log::open_file(*opts.log_file))
        std::fprintf(stderr, "WARN: cannot write log file %s\n", opts.log_file->c_str());
    phos::log::info("argv: " + phos::log::joined_argv(argc, argv));

    if (opts.scan) return run_scan(*opts.scan, opts.json);
    if (opts.pack) return phos::cli::run_pack(*opts.pack, opts.out.value_or(""), opts.json);
    if (opts.create) return phos::cli::run_create(opts, devkit_path("devkit/template"));
    if (opts.check_api) return run_check_api(devkit_path("devkit/phos.lua"), opts.json);
    if (opts.check_cart) return phos::cli::run_check_cart(*opts.check_cart, opts.json);
    if (opts.check_packs) {
        // 与运行模式同一套根解析（--root 优先，其次 exe 目录兜底）：校验的是"主机看到的内容根"
        resolve_content_root(opts.root);
        return run_check_packs(std::filesystem::current_path().string(), opts.json);
    }

    const auto paths = phos::platform::desktop_paths();
    if (paths.installed()) {
        namespace fs = std::filesystem;
        const auto data = paths.user_data() / "shell";
        std::error_code ec;
        for (const auto* sub : {"carts", "theme", "mods", "saves"}) {
            fs::create_directories(data / sub, ec);
            if (ec) {
                std::fprintf(stderr, "Cannot create %s: %s\\n", data.u8string().c_str(), ec.message().c_str());
                return 2;
            }
        }
        opts.data_prefix = data.string() + "/";
        if (!opts.save_dir) opts.save_dir = (data / "saves").string();
        if (!opts.config) opts.config = (data / "config.json").string();
        if (!opts.recent) opts.recent = (data / "recent.txt").string();
        if (!opts.root) {
            for (auto* arg : {&opts.save_dir, &opts.config, &opts.recent, &opts.screenshot})
                if (*arg) **arg = fs::absolute(**arg).string();
            if (opts.cart && fs::exists(*opts.cart)) opts.cart = fs::absolute(*opts.cart).string();
        }
    }
    resolve_content_root(opts.root);
    phos::App app;
    return app.run(opts);
}
