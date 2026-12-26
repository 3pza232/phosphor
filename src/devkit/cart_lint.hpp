#pragma once

#include <string>
#include <vector>

namespace phos::devkit {

enum class LintSeverity { info, warning, error };

struct LintIssue {
    LintSeverity severity = LintSeverity::info;
    std::string where;  // 出问题的文件（相对包根）
    int line = 0;       // 0 = 整个文件/包级
    std::string message;
};

struct LintReport {
    std::string cart_id;
    std::string path;
    std::vector<LintIssue> issues;
    int errors() const;
    int warnings() const;
    bool ok() const { return errors() == 0; }
};

/// 校验 manifest、入口和运行模块的 Lua 语法，不调用卡带回调。
/// 隐式全局、阻塞联机、侧栏覆盖和缺失模块等提示仅匹配字面写法。
LintReport lint_cart(const std::string& cart_dir);

} // namespace phos::devkit
