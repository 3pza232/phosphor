#pragma once

#include "core/json_lite.hpp"
#include "core/save_limits.hpp"

#include <map>
#include <optional>
#include <string>
#include <set>

namespace phos {

/// 卡带存档：saves/<卡带id>.sav，带版本/校验和的容器（格式 v2）。
///
/// 先写同目录临时文件并检查 flush/close，替换成功才提交内存状态。
/// 不提供断电后的物理持久性保证。
///
/// 值支持文本 / 数字 / 布尔 / 对象 / 数组（v2 正文就是一份 JSON 对象）；旧格式存档
/// （每行 key=value、无头部）继续可读，首次打开自动升级并保留 .v1 备份（重名时加序号）。
class SaveStore : public SaveLimits {
public:
    /// 存档值 = 通用 JSON 值：对象/数组可嵌套（Lua 表由 API 边界负责构造与拆解），
    /// 序列化稳定（对象键升序、数字可无损回读）。null 不是合法存档值。
    using Value = json::Value;
    static constexpr int kMaxTableDepth = 8;

    /// 打开（读取已有存档）；同一对象可复用，先清空上次的内容。
    /// 目录建不出来/临时文件写不进时降级为只读：读取照常，写入返回 false——绝不让卡带
    /// 以为存下了。旧档存在却读不出时也按只读处理，避免用空数据覆盖未知内容。
    /// slot 0 = 默认档 `<id>.sav`；1..9 = `<id>.s{n}.sav`（槽位互相独立）
    bool open(const std::string& save_dir, const std::string& cart_id, int slot = 0);

    // 切换或重新打开同一槽，失败时保留当前位置和快照。
    bool select_slot(int slot);
    int slot() const { return slot_; }
    bool erase_many(const std::set<std::string>& keys);

    /// 文本视图（字符串原样、数字/布尔/对象/数组转 JSON 文本；旧调用方与磁带码用）
    std::optional<std::string> get(const std::string& key) const;

    /// 带类型的值（卡带写数字/布尔/表后原样取回）
    std::optional<Value> get_value(const std::string& key) const;
    size_t size() const { return data_.size(); }
    bool writable() const { return writable_; }
    /// 写入并落盘；返回是否真的写进磁盘（键值越界、非法值、只读、I/O 失败都返回 false）
    bool set(const std::string& key, const Value& value);
    bool set(const std::string& key, const std::string& value) {
        return set(key, Value::of_text(value));
    }
    /// 删除并落盘；返回是否真的写进磁盘
    bool erase(const std::string& key);

    /// 批量更新。所有条目通过校验后一次落盘，失败时保留原状态。
    bool set_many(const std::map<std::string, Value>& changes);

    /// 当前槽的 v2 容器编码为十六进制，保留类型、卡带标识和校验和。
    std::string export_code() const;

    /// 从磁带码恢复存档（**整份替换**现有数据）。
    /// 码非法（含非十六进制字符、键值越界、条目过多）或写盘失败时不做任何改动并返回 false。
    bool import_code(const std::string& code);


private:
    /// 整份原子写盘（临时文件 + rename）；返回是否成功（调用方据此向卡带回报真实结果）
    bool flush(const std::map<std::string, Value>& data, bool migrating = false);

    // 空值表示打开时文件不存在。提交时在锁内核对原始字节，包括旧格式。
    std::optional<std::string> snapshot_;

    std::map<std::string, Value> data_;
    std::string path_;
    std::string cart_id_, directory_;
    int slot_ = 0;
    bool writable_ = false;
};

/// 存档值的文本视图：文本原样，其余取 JSON 文本（磁带码与旧 get() 的语义）
std::string save_text(const SaveStore::Value& value);

} // namespace phos
