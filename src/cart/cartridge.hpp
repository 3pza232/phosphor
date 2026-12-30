#pragma once

#include "core/cabinet.hpp"

#include "cart/cart_files.hpp"
#include "core/cart_info.hpp"
#include "cart/save_store.hpp"
#include "cart/scene.hpp"
#include "core/defaults.hpp"

#include <sol/sol.hpp>

#include <map>
#include <string>
#include <vector>

namespace phos {
class HostContext;
struct Palette;
}

namespace phos {

/// 解析 manifest.lua 文本（沙箱执行，仅允许返回纯数据表）。
/// 失败时填充 info.error。
CartInfo parse_manifest(const std::string& manifest_text, const std::string& cart_path);

/// 卡带架样式包的绘制上下文：App 每帧组装，Cartridge 翻成只读 Lua 表交给 `draw(ctx)`。
/// 纯数据、不含 sol 类型——调用方（App）不必接触 Lua，就能把架子状态喂给内容包。
struct ShelfDrawContext {
    const std::vector<CartInfo>* carts = nullptr;  // 已按搜索过滤的卡带（1 基 cursor 与它配套）
    int cursor = 0;                                // 选中项（0 基）
    int content_x = 0, content_y = 0;              // 内容区（相对整屏网格）
    int content_w = 0, content_h = 0;
    bool english = false;                          // ctx.lang（"en" / "zh"）
    // 界面配色（取自卡带架所用的 ui::Style + 主题面板色）：包照搬上色，不写死 rgb
    Color fg{0, 0, 0}, accent{0, 0, 0}, frame{0, 0, 0};
    Color dim{0, 0, 0}, bg{0, 0, 0}, panel{0, 0, 0};
    float time = 0.0f;  // 供动画（卡带架自己的时钟，不掺墙钟）
};

/// 一张已加载的卡带（或主机自带的 Lua 动画脚本，如皮肤的开机动画）：
/// 独立 Lua 沙箱 + 生命周期。主机永不因卡带而死：一切 Lua 错误被捕获。
class Cartridge {
public:
    /// 装配时传入的宿主及其设备必须比脚本活得久，包括 Lua 关闭时的终结回调。
    ~Cartridge();
    /// 加载整张卡带（读取 manifest、校验、装配沙箱）并执行 init。
    bool load(const std::string& cart_path, HostContext& host);

    /// 加载包内任意入口脚本（用于 skin 的 boot.lua 等主机脚本，不要求 manifest）
    bool load_entry(const std::string& pack_dir, const std::string& entry, HostContext& host);

    /// 加载卡带架样式包（`theme/shelf/<id>/shelf.lua`）。契约：必须有 `draw(ctx)`，
    /// `update(dt)` 可选；不满足则整包判为不可用（回退内置样式由调用方处理）
    bool load_shelf(const std::string& pack_dir, HostContext& host);

    /// 组装只读 ctx 表并调用包的 `draw(ctx)`。返回 false = 脚本报错（调用方回退内置）
    bool shelf_draw(const ShelfDrawContext& ctx);

    /// 每逻辑帧调用。Lua 错误返回 false（此后卡带不可再用）。
    bool update(float dt);
    bool draw();

    /// 场景栈：卡带侧的"界面/模态层"（phos.scene）。由引擎按固定顺序推进/绘制
    SceneStack& scenes() { return scenes_; }
    const SceneStack& scenes() const { return scenes_; }
    /// 栈顶是否有声明 pause_world 的场景（真 = App 跳过本卡带的 update）
    bool scene_pause_world() const { return scenes_.pause_world(); }
    /// 推进栈顶场景（脚本错误 → 设置 error_ 并返回 false）
    bool scene_update(float dt);
    /// 从底到顶绘制场景（在卡带 draw 之后调用，压在世界之上）
    bool scene_draw();

    const CartInfo& info() const { return info_; }
    const std::string& error() const { return error_; }
    int sidebar_width() const { return info_.sidebar_w; }

    /// 存档句柄：manifest 未声明 `save = true` 时返回 nullptr。
    /// 主机侧读存档（磁带码菜单）走这里，不必知道卡带内部怎么存
    SaveStore* save() { return info_.wants_save ? &save_ : nullptr; }
    /// 切换存档槽（0..SaveStore::kMaxSlot）：重新打开同一卡带的对应档，
    /// 指针不变（API 持有的 &save_ 仍然有效）；返回是否成功打开
    bool open_save_slot(int slot);
    int save_slot() const { return save_slot_; }

    /// Lua 堆占用（KB），供调试台观测
    int lua_memory_kb() const;

    /// agent 观测：卡带可选定义全局函数 `debug_state()`，返回其结果的 JSON 片段；
    /// 未定义时用 `phos.observe{...}` 登记的字段（每个字段可为函数，查询时求值）；
    /// 都没有或调用出错时返回空串（观测失败绝不影响主机与卡带）
    std::string debug_state_json();

    /// phos.observe 的落点：登记一份"查询时求值"的观测表
    void set_observe(sol::table spec) { observe_ = spec; }
    bool has_observe() const { return observe_.valid(); }
    /// agent 观测：读取卡带 Lua 全局变量（点分路径，如 `score`、`cfg.level`）；
    /// 不存在或不可序列化时返回空串
    std::string global_json(const std::string& path);

    /// 开机动画可声明自己的时长（秒）：脚本顶层写 `duration = <数>` 或 `function duration() ... end`。
    /// 未声明 / 非法时返回 fallback。用来让"开机播多久"由动画自己决定
    float declared_seconds(float fallback);
    /// 输出首帧已校验的开孔，避免实际显示时再次执行脚本的字段访问器。
    bool load_cabinet(const std::string& dir, HostContext& host, Color enamel, bool glass,
                      Aperture* opening = nullptr);

    /// 卡带注册的一个可实时调参数（`phos.debug.*`）：get 读当前值、set 写回。
    /// name / group 是**可本地化**的（字符串，或 { zh =, en = } 表）——界面语言切换时篮子文案跟着变。
    /// 带 sol 类型，故留在 cart/；控制台只吃它的纯数据快照（`DebugParamView`）
    struct DebugRegistration {
        Localized name;
        std::vector<Localized> group;  // 折叠分组路径（空 = 顶层直接显示）
        DebugKind kind = DebugKind::number;
        sol::protected_function get;
        sol::protected_function set;
        float min = 0.0f, max = 1.0f, step = 0.01f;
    };

    /// `phos.debug.number / integer / toggle` 的落地：登记一个可实时调的参数。
    /// 名字空或 get 不是函数则拒。
    bool debug_register(Localized name, std::vector<Localized> group, DebugKind kind,
                        sol::protected_function get, sol::protected_function set, float min,
                        float max, float step);

    size_t debug_param_count() const { return debug_regs_.size(); }

    /// 第 i 个参数的**纯数据**快照：名字 + 分组路径 + 类型 + 当前值（调 get）+ 范围。get 出错时 ok=false。
    struct DebugParamView {
        Localized name;
        std::vector<Localized> group;
        DebugKind kind = DebugKind::number;
        float value = 0.0f;
        float min = 0.0f, max = 1.0f, step = 0.01f;
        bool ok = false;
    };
    DebugParamView debug_param(size_t index);

    /// 写第 i 个参数（调 set）；越界或无 set 返回 false
    bool debug_param_write(size_t index, float value);

    /// 色板热更新（切换主题时重写 phos.color 常量）
    void apply_palette(const Palette& palette);

private:
    bool assemble(const std::string& entry, HostContext& host);
    bool call_guard(const char* phase, sol::protected_function& fn);
    /// 卡带内模块加载：require("music") → music.lua 或 music/init.lua（带缓存）
    sol::object load_module(const std::string& name, std::string& error);

    HostContext* host_ = nullptr;
    sol::state lua_;
    /// 场景栈声明在 lua_ 之后：析构时先于 Lua 状态销毁，回调引用不会悬空
    SceneStack scenes_;
    sol::table observe_;  ///< phos.observe 登记的表（同上：晚于 lua_ 声明，先于它销毁）
    std::map<std::string, sol::object> module_cache_;  // 声明在 lua_ 之后：先于 state 析构
    std::vector<std::string> loading_;  // 当前 require 链，按实际文件识别递归
    sol::protected_function init_fn_;
    sol::protected_function update_fn_;
    sol::protected_function draw_fn_;
    CartFiles files_;  // 持有包引用：卡带存活期间 API 可随时读取包内资源
    CartInfo info_;
    std::string save_dir_;
    int save_slot_ = 0;
    SaveStore save_;
    std::vector<DebugRegistration> debug_regs_;  // phos.debug.number 登记的参数
    std::string error_;
};

} // namespace phos