#pragma once

#include "shell/save_view.hpp"

namespace phos {

/// 管理界面与本地存档目录之间的适配器。只展示主机能按 ID、槽号重新定位的文件。
class SaveCatalog {
public:
    explicit SaveCatalog(std::string directory);
    std::vector<save::Entry> scan() const;
    bool remove(const save::Entry& entry) const;
    bool export_code(const save::Entry& entry, std::string& name, std::string& code) const;

private:
    std::string directory_;
};

} // namespace phos
