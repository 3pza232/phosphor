#include "cli/commands.hpp"
#include "core/json_lite.hpp"
#include "devkit/cart_lint.hpp"
#include "devkit/packer.hpp"

#include <cstdio>

namespace phos::cli {

/// --check-cart：静态检查一张卡带（不运行它）。有 error 时退出码 2；warning 只报告
int run_check_cart(const std::string& dir, bool json) {
    const phos::devkit::LintReport report = phos::devkit::lint_cart(dir);
    const auto severity_name = [](phos::devkit::LintSeverity severity) -> const char* {
        switch (severity) {
            case phos::devkit::LintSeverity::error: return "error";
            case phos::devkit::LintSeverity::warning: return "warn";
            default: return "info";
        }
    };
    if (json) {
        std::printf("{\"ok\":%s,\"id\":\"%s\",\"path\":\"%s\",\"errors\":%d,\"warnings\":%d,\"issues\":[",
                    report.ok() ? "true" : "false", phos::json::escape(report.cart_id).c_str(),
                    phos::json::escape(report.path).c_str(), report.errors(), report.warnings());
        bool first = true;
        for (const auto& issue : report.issues) {
            if (!first) std::printf(",");
            std::printf("{\"severity\":\"%s\",\"where\":\"%s\",\"line\":%d,\"message\":\"%s\"}",
                        severity_name(issue.severity), phos::json::escape(issue.where).c_str(),
                        issue.line, phos::json::escape(issue.message).c_str());
            first = false;
        }
        std::printf("]}\n");
    } else {
        for (const auto& issue : report.issues) {
            const std::string where = issue.line > 0
                                          ? issue.where + ":" + std::to_string(issue.line)
                                          : (issue.where.empty() ? "<cart>" : issue.where);
            std::printf("%-5s %-30s %s\n", severity_name(issue.severity), where.c_str(),
                        issue.message.c_str());
        }
        std::printf("%s: %d error(s), %d warning(s)\n",
                    report.cart_id.empty() ? dir.c_str() : report.cart_id.c_str(), report.errors(),
                    report.warnings());
    }
    return report.ok() ? 0 : 2;
}

/// --pack：把卡带目录打包成 .phos
int run_pack(const std::string& dir, const std::string& output, bool json) {
    phos::devkit::PackResult result;
    const bool ok = phos::devkit::pack_cart(dir, output, result);

    if (json) {
        std::printf("{\"ok\":%s,\"id\":\"%s\",\"output\":\"%s\",\"files\":%d,\"error\":%s%s%s}\n",
                    ok ? "true" : "false", phos::json::escape(result.cart_id).c_str(),
                    phos::json::escape(result.output_path).c_str(), result.file_count,
                    ok ? "null" : "\"", ok ? "" : phos::json::escape(result.error).c_str(),
                    ok ? "" : "\"");
    } else if (ok) {
        std::printf("packed %d files -> %s\n", result.file_count, result.output_path.c_str());
    } else {
        std::fprintf(stderr, "ERROR: %s\n", result.error.c_str());
    }
    return ok ? 0 : 2;
}

/// --new：从 DevKit 模板生成卡带骨架（--id / --name / --author 在这里一次命名）
int run_create(const phos::CliOptions& opts, const std::string& template_dir) {
    // 卡带默认落在"当前目录下的 carts/"里——正常启动（双击或从安装目录运行）时，
    // 当前目录就是 exe 所在目录，于是 `--new mygame` 等价于 `--new carts/mygame`。
    // 只给名字就够，不必自己拼 carts/；要放到别处就传带路径的形式。
    std::string target = *opts.create;
    const bool bare_name = target.find('/') == std::string::npos &&
                           target.find('\\') == std::string::npos;
    if (bare_name) target = "carts/" + target;

    // 建卡时能定的身份一次填好：id / 标题 / 作者；留空的走默认值
    phos::devkit::ScaffoldInfo info;
    info.id = opts.id.value_or("");
    info.name = opts.name.value_or("");
    info.author = opts.author.value_or("");

    std::string error;
    int files = 0;
    const bool ok = phos::devkit::scaffold_cart(template_dir, target, info, files, error);

    if (opts.json) {
        std::printf("{\"ok\":%s,\"target\":\"%s\",\"template\":\"%s\",\"files\":%d,\"error\":%s%s%s}\n",
                    ok ? "true" : "false", phos::json::escape(target).c_str(),
                    phos::json::escape(template_dir).c_str(), files, ok ? "null" : "\"",
                    ok ? "" : phos::json::escape(error).c_str(), ok ? "" : "\"");
    } else if (ok) {
        std::printf("created cart skeleton at %s   (%d file(s))\n", target.c_str(), files);
    } else {
        std::fprintf(stderr, "ERROR: %s\n", error.c_str());
    }
    return ok ? 0 : 2;
}

} // namespace phos::cli
