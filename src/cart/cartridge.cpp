#include "cart/cartridge.hpp"

#include "api/host_api.hpp"
#include "api/inspect.hpp"
#include "api/lua_guard.hpp"
#include "api/lua_sandbox.hpp"
#include "api/lua_value.hpp"
#include "core/defaults.hpp"
#include "core/log.hpp"
#include "core/version.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>

namespace phos {

namespace {

constexpr size_t kMaxDebugParams = 128; // phos.debug.* 的登记上限（每帧要调全部 get）

} // namespace

CartInfo parse_manifest(const std::string& manifest_text, const std::string& cart_path) try {
    CartInfo info;
    info.path = cart_path;

    sol::state lua;
    // manifest 也是不可信输入（而且每次扫描卡带目录都会执行）：与卡带、内容包共用同一套
    // 沙箱底线（白名单库 / 无文件与加载函数 / 看门狗）。print 不重定向——清单只声明、不产日志
    lua_sandbox::open(lua, {sol::lib::base, sol::lib::string, sol::lib::table}, nullptr);

    lua_guard::BudgetScope budget;
    auto result = lua.safe_script(manifest_text, &sol::script_pass_on_error,
                                  "@" + cart_path + "/manifest.lua");
    if (!result.valid()) {
        sol::error err = result;
        info.error = std::string("manifest.lua error: ") + err.what();
        return info;
    }
    sol::object ret = result;
    if (!ret.is<sol::table>()) {
        info.error = "manifest.lua must return a table";
        return info;
    }
    sol::table t = ret.as<sol::table>();

    auto get_str = [&t](const char* key) -> std::string {
        sol::object v = t[key];
        return v.is<std::string>() ? v.as<std::string>() : std::string();
    };
    info.id = get_str("id");
    // name/desc 两种写法都认：字符串（中英同文）或 { zh = …, en = … }（读取规则见 lua_sandbox）
    const lua_sandbox::Localized name = lua_sandbox::read_localized(t, "name");
    info.name = Localized{name.zh, name.en};
    info.author = get_str("author");
    info.version = get_str("version");
    const lua_sandbox::Localized desc = lua_sandbox::read_localized(t, "desc");
    info.desc = Localized{desc.zh, desc.en};

    info.entry = get_str("entry");

    if (info.id.empty()) info.error = "manifest missing required field: id";
    else if (!is_valid_cart_id(info.id))
        info.error = "manifest id must match [a-z0-9-]{1,64}: " + info.id;
    else if (info.entry.empty()) info.error = "manifest missing required field: entry";
    else info.error.clear();

    // API 世代：高于主机支持的版本直接拒绝，避免运行到一半才撞上缺失接口
    // 先按 Lua 数值核对范围。16.0 是合法世代，64 位整数也不能先截成 int。
    const sol::object api = t["phos_api"];
    if (api.valid()) {
        const double requested = api.get_type() == sol::type::number ? api.as<double>() : 0;
        if (!std::isfinite(requested) || requested < 1 || requested != std::floor(requested))
            info.error = "manifest phos_api must be a positive integer";
        else if (requested > kPhosApiVersion) {
            const auto version = requested <= 1000000 ? std::to_string(static_cast<int>(requested)) : ">1000000";
            info.error = "cart needs phos API v" + version + " (host supports v" +
                         std::to_string(kPhosApiVersion) + ")";
        }
    }

    info.palette = builtin_palette();
    info.palette->id = info.id;
    sol::object colors = t["colors"];
    if (colors.is<sol::table>()) {
        auto slots = colors.as<sol::table>();
        for (size_t i = 0; i < kPaletteSlots; ++i) {
            auto& slot = info.palette->slots[i];
            slot = api::read_color(slots[kPaletteSlotNames[i]], slot);
        }
    } else if (colors.valid()) {
        info.error = "manifest colors must be a table";
    }

    sol::object sidebar = t["sidebar"];
    if (sidebar.is<sol::table>()) {
        sol::object w = sidebar.as<sol::table>()["w"];
        if (w.get_type() == sol::type::number) {
            const double width = w.as<double>();
            if (!std::isfinite(width) || width != std::floor(width))
                info.error = "manifest sidebar.w must be an integer";
            else
                info.sidebar_w = static_cast<int>(std::clamp(width, 0.0, double(kPanelMaxW)));
        }
    }

    sol::object save = t["save"];
    if (save.is<bool>()) info.wants_save = save.as<bool>();

    // 像素图标：icon = { "...", "..." }，icon_colors = { ["#"] = {r,g,b} }
    sol::object icon = t["icon"];
    if (icon.is<sol::table>()) {
        sol::table rows = icon.as<sol::table>();
        for (size_t i = 1; i <= rows.size(); ++i) {
            sol::object v = rows[i];
            if (v.is<std::string>()) info.icon_rows.push_back(v.as<std::string>());
        }
    }
    // 与卡带精灵共用同一份"字符画取色"读取（api::read_char_color_map）：
    // 同一个 icon_colors 表在卡带架与卡带里必须解释成同一组颜色
    info.icon_colors = api::read_char_color_map(t["icon_colors"]);
    return info;
} catch (const sol::error& error) {
    // safe_script 只保护执行阶段。读返回表时，旧卡带的 __index 也可能执行 Lua 并报错。
    CartInfo failed;
    failed.path = cart_path;
    failed.error = std::string("manifest.lua field error: ") + error.what();
    return failed;
}

bool Cartridge::load(const std::string& cart_path, HostContext& host) {
    // 先摘掉上一张卡带的存档指针：下面几条早退路径不会再碰它，而调用方可能已经
    // 销毁了那个 Cartridge（成员 save_ 随之消失），留着就是悬垂指针
    host.save = nullptr;
    files_ = CartFiles::open(cart_path);
    if (!files_.valid()) {
        error_ = "cart path not found: " + cart_path;
        return false;
    }

    auto manifest_text = files_.read("manifest.lua");
    if (!manifest_text) {
        error_ = "cart missing manifest.lua";
        return false;
    }
    info_ = parse_manifest(*manifest_text, cart_path);
    if (!info_.error.empty()) {
        error_ = info_.error;
        return false;
    }

    // 存档：声明 save = true 的卡带获得私有存档空间
    if (info_.wants_save) {
        save_dir_ = host.save_dir;
        save_slot_ = 0;
        save_.open(save_dir_, info_.id, 0);
        host.save = &save_;
    } else {
        host.save = nullptr;
    }

    // 面板宽度必须在卡带脚本运行**之前**就位：卡带的 init() 里往往会立刻用
    // phos.panel.size() 或 phos.ui.region(..., { surface = "panel" }) 排版，
    // 那时若还是 0，卡带量到的面板尺寸就是错的——宽度是随包走的布局事实
    host.panel_w = info_.sidebar_w;
    const auto& slots = info_.palette->slots;
    host.panel_bg = mix(slots[size_t(PaletteSlot::black)], slots[size_t(PaletteSlot::white)], .08f);
    return assemble(info_.entry, host);
}

bool Cartridge::load_entry(const std::string& pack_dir, const std::string& entry,
                           HostContext& host) {
    files_ = CartFiles::open(pack_dir);
    if (!files_.valid()) {
        error_ = "pack path not found: " + pack_dir;
        return false;
    }
    info_.id = "host-script";
    info_.name.zh = entry;
    host.save = nullptr;  // 主机脚本不参与存档
    return assemble(entry, host);
}

bool Cartridge::load_shelf(const std::string& pack_dir, HostContext& host) {
    files_ = CartFiles::open(pack_dir);
    if (!files_.valid()) {
        error_ = "shelf pack path not found: " + pack_dir;
        return false;
    }
    info_.id = "host-shelf";
    info_.name.zh = "shelf.lua";
    host.save = nullptr;  // 卡带架样式包与存档无关
    if (!assemble("shelf.lua", host)) return false;
    // draw(ctx) 是这类包的契约本身：缺了它整包不可用，由调用方回退内置样式。
    // （不像卡带/动画那样"没有 draw 就什么都不画"——那会留一块空白内容区）
    if (!draw_fn_.valid()) {
        error_ = "shelf.lua must define draw(ctx)";
        return false;
    }
    return true;
}

bool Cartridge::shelf_draw(const ShelfDrawContext& c) {
    if (!draw_fn_.valid()) return false;

    // 组装只读 ctx：carts 按当前搜索过滤后的顺序给，cursor 转 1 基（Lua 习惯）。
    // 颜色也走表，包用 phos.color.rgb 还原——引擎不替内容定色
    sol::table ctx = lua_.create_table();
    sol::table carts = lua_.create_table();
    if (c.carts) {
        int index = 1;
        for (const CartInfo& cart : *c.carts) {
            sol::table entry = lua_.create_table();
            entry["id"] = cart.id;
            entry["version"] = cart.version;
            entry["name"] = cart.name.get(c.english);
            entry["desc"] = cart.desc.get(c.english);
            sol::table rows = lua_.create_table();
            for (size_t i = 0; i < cart.icon_rows.size(); ++i)
                rows[i + 1] = cart.icon_rows[i];
            entry["icon_rows"] = rows;
            sol::table colors = lua_.create_table();
            for (const auto& kv : cart.icon_colors) {
                sol::table rgb = lua_.create_table();
                rgb["r"] = kv.second.r;
                rgb["g"] = kv.second.g;
                rgb["b"] = kv.second.b;
                colors[std::string(1, kv.first)] = rgb;
            }
            entry["icon_colors"] = colors;
            entry["broken"] = !cart.error.empty();
            carts[index++] = entry;
        }
    }
    ctx["carts"] = carts;
    ctx["cursor"] = c.cursor + 1;
    ctx["count"] = c.carts ? static_cast<int>(c.carts->size()) : 0;

    sol::table content = lua_.create_table();
    content["x"] = c.content_x;
    content["y"] = c.content_y;
    content["w"] = c.content_w;
    content["h"] = c.content_h;
    ctx["content"] = content;

    ctx["lang"] = c.english ? "en" : "zh";

    sol::table colors = lua_.create_table();
    const auto put_color = [this, &colors](const char* key, const Color& color) {
        sol::table rgb = lua_.create_table();
        rgb["r"] = color.r;
        rgb["g"] = color.g;
        rgb["b"] = color.b;
        colors[key] = rgb;
    };
    put_color("fg", c.fg);
    put_color("accent", c.accent);
    put_color("frame", c.frame);
    put_color("dim", c.dim);
    put_color("bg", c.bg);
    put_color("panel", c.panel);
    ctx["colors"] = colors;

    ctx["time"] = c.time;

    lua_guard::BudgetScope guard;  // 包脚本每帧都跑，预算与卡带同一道闸
    const sol::protected_function_result result = draw_fn_(ctx);
    if (!result.valid()) {
        sol::error err = result;
        error_ = "shelf '" + info_.id + "' error in draw: " + err.what();
        return false;
    }
    return true;
}

Cartridge::~Cartridge() {
    // lua_close 仍会调用表的 __gc。先断开指向本对象成员的入口，再析构场景与模块。
    if (host_ && host_->cart == this) host_->detach_script();
}

bool Cartridge::assemble(const std::string& entry, HostContext& host) try {
    host_ = &host;
    host.cart = this;
    scenes_.clear();          // 重载/换入口时旧场景作废（引用属于即将复用的同一个 state）
    host.scenes = &scenes_;   // phos.scene 的唯一落点
    host.cart_files = &files_;  // 包内资源（音频等）对本卡带开放
    host.cart_info = &info_;    // 身份也要在脚本之前就位：init() 里往往就要用（phos.cart）

    auto entry_src = files_.read(entry);
    if (!entry_src) {
        error_ = "entry script not found: " + entry;
        return false;
    }

    // --- 装配沙箱：白名单库 + phos.* API ---
    // 沙箱底线（摘文件/加载函数、看门狗、print 汇入日志）与内容包共用 lua_sandbox；
    // 库集合与 phos.* 是卡带自己的白名单，留在这里
    lua_sandbox::open(lua_,
                      {sol::lib::base, sol::lib::math, sol::lib::string, sol::lib::table,
                       sol::lib::utf8},
                      "cart");

    // 卡带内模块加载：只允许读取本包内的 .lua，模块可拆分为多个文件
    lua_["require"] = [this, &host](const std::string& name) {
        std::string error;
        sol::object value = sol::nil;
        if (host.cart == this) value = load_module(name, error);  // 关闭阶段不访问模块缓存
        return std::make_pair(std::move(value), std::move(error));
    };
    // C++ 栈退干净后再由 Lua 抛错。避免逐层抛 C++ 异常、重复打印堆栈。
    auto wrapper = lua_.safe_script(R"(
        local read, raise = require, error
        function require(name)
            local value, message = read(name)
            if message ~= "" then raise(message, 0) end
            return value
        end
    )", &sol::script_pass_on_error, "@phos/require");
    if (!wrapper.valid()) {
        sol::error err = wrapper;
        error_ = err.what();
        return false;
    }

    register_host_api(lua_, host);

    // 顶层脚本和 init 是两次独立入口。嵌套的 require 仍受当前入口的截止时间约束。
    {
        lua_guard::BudgetScope entry_guard;
        auto loaded = lua_.safe_script(*entry_src, &sol::script_pass_on_error,
                                       "@" + info_.id + "/" + entry, sol::load_mode::text);
        entry_src.reset();
        if (!loaded.valid()) {
            sol::error err = loaded;
            error_ = "cart '" + info_.id + "' entry script error: " + err.what();
            return false;
        }
        auto grab = [this](const char* name) {
            sol::object fn = lua_[name];
            return fn.is<sol::protected_function>()
                       ? fn.as<sol::protected_function>()
                       : sol::protected_function();
        };
        init_fn_ = grab("init");
        update_fn_ = grab("update");
        draw_fn_ = grab("draw");
    }

    if (init_fn_.valid())
        return call_guard("init", init_fn_);
    return true;
} catch (const sol::error& error) {
    error_ = "cart '" + info_.id + "' entry field error: " + error.what();
    return false;
}

sol::object Cartridge::load_module(const std::string& name, std::string& error) {
    std::string path = name;
    std::replace(path.begin(), path.end(), '.', '/');
    std::replace(path.begin(), path.end(), '\\', '/');
    if (path.empty() || path.find("//") != std::string::npos) return sol::nil;
    if (auto it = module_cache_.find(path); it != module_cache_.end()) return it->second;

    // foo.lua 优先于 foo/init.lua。后者与显式 require("foo.init") 共用实例。
    const std::string request = path;
    auto source = files_.read(path + ".lua");
    if (!source) {
        path += "/init";
        if (auto it = module_cache_.find(path); it != module_cache_.end())
            return module_cache_.emplace(request, it->second).first->second;
        source = files_.read(path + ".lua");
    }
    if (!source) {
        log::warn("[cart] module not found: " + name);
        return sol::nil;  // 保留可选模块探测语义。
    }

    // 限制嵌套的 C++ / Lua 调用栈。失败路径也要出栈，允许 pcall 后重试。
    if (std::find(loading_.begin(), loading_.end(), path) != loading_.end()) {
        error = "circular require: " + path + ".lua";
        return sol::nil;
    }
    if (loading_.size() >= 32) {
        error = "require depth exceeds 32: " + path;
        return sol::nil;
    }
    loading_.push_back(path);
    struct Pop {
        std::vector<std::string>& stack;
        ~Pop() { stack.pop_back(); }
    } pop{loading_};

    lua_guard::BudgetScope budget;
    // 编译后立即释放源码，避免嵌套 require 同时保留整条调用链的文件。
    // 两条路径都在栈顶留下一个值。只让最外层受保护的入口生成 traceback。
    lua_State* state = lua_.lua_state();
    const auto chunk = "@" + info_.id + "/" + path + ".lua";
    const int loaded = luaL_loadbufferx(state, source->data(), source->size(), chunk.c_str(), "t");
    source.reset();
    if (loaded != LUA_OK || lua_pcall(state, 0, 1, 0) != LUA_OK) {
        const char* message = lua_tostring(state, -1);
        error = message && *message ? message : "module failed: " + path + ".lua";
        lua_pop(state, 1);
        return sol::nil;
    }
    sol::object value(state, -1);
    lua_pop(state, 1);
    if (value == sol::nil)
        value = sol::make_object(state, true);
    module_cache_.emplace(path, value);
    if (path != request) module_cache_.emplace(request, value);
    return value;
}

bool Cartridge::open_save_slot(int slot) {
    if (!info_.wants_save) return false;
    if (slot < 0 || slot > SaveStore::kMaxSlot) return false;
    if (save_dir_.empty()) return false;
    SaveStore candidate;
    if (!candidate.open(save_dir_, info_.id, slot)) return false;
    save_ = std::move(candidate);
    save_slot_ = slot;
    return true;
}

int Cartridge::lua_memory_kb() const {
    return lua_gc(lua_.lua_state(), LUA_GCCOUNT, 0);
}

bool Cartridge::scene_update(float dt) {
    if (scenes_.depth() == 0) return true;
    std::string err;
    if (scenes_.update(dt, err)) return true;
    error_ = "cart '" + info_.id + "' scene error in update: " + err;
    return false;
}

bool Cartridge::scene_draw() {
    if (scenes_.depth() == 0) return true;
    std::string err;
    if (scenes_.draw(err)) return true;
    error_ = "cart '" + info_.id + "' scene error in draw: " + err;
    return false;
}

bool Cartridge::call_guard(const char* phase, sol::protected_function& fn) {
    lua_guard::BudgetScope guard;  // init / draw 等卡带入口都经这里
    auto result = fn();
    if (!result.valid()) {
        sol::error err = result;
        error_ = "cart '" + info_.id + "' error in " + phase + ": " + err.what();
        return false;
    }
    return true;
}

std::string Cartridge::debug_state_json() {
    lua_guard::BudgetScope guard;  // 观测入口也执行卡带代码（死循环一样不该拖死主机）

    // 1) 显式 debug_state()：老卡带的写法，语义最自由
    sol::object candidate = lua_.globals().raw_get<sol::object>("debug_state");
    if (candidate.is<sol::function>()) {
        sol::protected_function call = candidate;
        const sol::protected_function_result result = call();
        if (!result.valid() || result.return_count() == 0) return {};
        return lua_value_to_json(result.get<sol::object>(), 4);
    }

    // 2) phos.observe{...}：声明式写法——字段可以是值，也可以是"查询时求值"的函数。
    //    于是卡带不必为了给 agent 看而维护一份手写快照（也不会与真实状态脱节）
    if (!observe_.valid()) return {};
    sol::table snapshot = lua_.create_table();
    // getter 可以重新注册观测或修改原表。先冻结本次字段和函数引用，再执行脚本，
    // 避免在 lua_next 遍历期间删键导致下一次取值失败。
    std::vector<std::pair<std::string, sol::protected_function>> getters;
    for (const auto& entry : observe_) {
        if (entry.first.get_type() != sol::type::string) continue;
        if (entry.second.get_type() == sol::type::function)
            getters.emplace_back(entry.first.as<std::string>(), entry.second.as<sol::protected_function>());
        else snapshot.raw_set(entry.first, entry.second);
    }
    for (auto& [key, getter] : getters) {
        const sol::protected_function_result called = getter();
        if (called.valid() && called.return_count() > 0)
            snapshot.raw_set(key, called.get<sol::object>());
    }
    // 深度 4：常见形状是"若干实体的若干字段"（表里套数组、数组里套表）
    return lua_value_to_json(snapshot, 4);
}

std::string Cartridge::global_json(const std::string& path) {
    if (path.empty()) return {};

    sol::object current = lua_.globals();
    size_t begin = 0;
    while (begin <= path.size()) {
        const size_t dot = path.find('.', begin);
        const std::string part =
            path.substr(begin, dot == std::string::npos ? std::string::npos : dot - begin);
        if (part.empty() || !current.is<sol::table>()) return {};
        current = current.as<sol::table>().raw_get<sol::object>(part);
        if (current == sol::nil) return {};
        if (dot == std::string::npos) break;
        begin = dot + 1;
    }
    return lua_value_to_json(current, 2);
}

bool Cartridge::load_cabinet(const std::string& dir, HostContext& host, Color enamel, bool glass,
                             Aperture* opening) try {
    lua_["cabinet"] = lua_.create_table_with("r", int(enamel.r), "g", int(enamel.g),
                                             "b", int(enamel.b), "glass", glass);
    if (!load_entry(dir, "cabinet.lua", host) || !draw()) return false;
    lua_guard::BudgetScope guard;
    Aperture hole;
    sol::object obj = lua_["aperture"];
    if (obj.is<sol::table>()) {
        const auto a = obj.as<sol::table>();
        hole = {api::read_integer(a["x"], -1), api::read_integer(a["y"], -1),
                api::read_integer(a["w"], 0), api::read_integer(a["h"], 0)};
    }
    const auto* layer = host.layers.find("case");
    if (!layer || !layer->has_pixels || !layer->visible || !hole.fits(layer->pixels)) {
        error_ = "expected visible case layer and 16:9 aperture within its bounds";
        return false;
    }
    if (opening) *opening = hole;
    return true;
} catch (const sol::error& error) {
    error_ = std::string("cabinet.lua aperture error: ") + error.what();
    return false;
}

float Cartridge::declared_seconds(float fallback) {
    sol::object d = lua_.globals().raw_get<sol::object>("duration");
    if (d.is<sol::function>()) {
        lua_guard::BudgetScope guard;
        sol::protected_function call = d;
        const sol::protected_function_result r = call();
        if (!r.valid() || r.get_type() != sol::type::number) return fallback;
        d = r.get<sol::object>();
    }
    if (d.get_type() != sol::type::number) return fallback;
    const double seconds = d.as<double>();
    if (!std::isfinite(seconds) || std::abs(seconds) > std::numeric_limits<float>::max())
        return fallback;
    return static_cast<float>(seconds);
}

void Cartridge::apply_palette(const Palette& palette) {
    apply_palette_to(lua_, palette);
}

bool Cartridge::debug_register(Localized name, std::vector<Localized> group, DebugKind kind,
                               sol::protected_function get, sol::protected_function set, float min,
                               float max, float step) {
    if ((name.zh.empty() && name.en.empty()) || !get.valid()) return false;
    if (debug_regs_.size() >= kMaxDebugParams) return false;  // 上限：每帧要调全部 get，不设限会被拖慢
    // 同名**同组**才拒；不同分组下允许重名（"武器/火箭/伤害" 与 "武器/手雷/伤害" 本就是两项）
    const auto same_label = [](const Localized& a, const Localized& b) {
        return a.zh == b.zh && a.en == b.en;
    };
    for (const DebugRegistration& reg : debug_regs_) {
        if (reg.group.size() != group.size() || !same_label(reg.name, name)) continue;
        bool same_group = true;
        for (size_t k = 0; k < group.size() && same_group; ++k)
            same_group = same_label(reg.group[k], group[k]);
        if (same_group) return false;
    }
    DebugRegistration reg;
    reg.name = std::move(name);
    reg.group = std::move(group);
    reg.kind = kind;
    reg.get = std::move(get);
    reg.set = std::move(set);
    reg.min = min;
    reg.max = max > min ? max : min + 1.0f;
    reg.step = step > 0.0f ? step : 0.01f;
    debug_regs_.push_back(std::move(reg));
    return true;
}

Cartridge::DebugParamView Cartridge::debug_param(size_t index) {
    DebugParamView out;
    if (index >= debug_regs_.size()) return out;
    const DebugRegistration& reg = debug_regs_[index];
    out.name = reg.name;
    out.group = reg.group;
    out.kind = reg.kind;
    out.min = reg.min;
    out.max = reg.max;
    out.step = reg.step;
    lua_guard::BudgetScope guard;  // get 是卡带代码：同样受看门狗约束
    const sol::protected_function_result r = reg.get();
    if (!r.valid()) return out;  // 读失败：ok=false，控制台按"取不到"处理
    const sol::object v = r;
    if (v.is<bool>()) {  // 布尔参数：get 直接返回 true/false
        out.value = v.as<bool>() ? 1.0f : 0.0f;
        out.ok = true;
    } else if (v.is<double>() || v.is<int>()) {
        out.value = v.as<float>();
        out.ok = true;
    }
    return out;
}

bool Cartridge::debug_param_write(size_t index, float value) {
    if (index >= debug_regs_.size()) return false;
    DebugRegistration& reg = debug_regs_[index];
    if (!reg.set.valid()) return false;
    lua_guard::BudgetScope guard;
    // 按类型给**合适的 Lua 值**：布尔给 true/false（Lua 里 0 为真，给 0 会"关不掉"）、
    // 整数给整数（给浮点会让 HUD 显示 "5.0"）、浮点给浮点。于是卡带的 setter 直接 `x = v`
    // 就是对类型，不必自己兜
    sol::object arg;
    if (reg.kind == DebugKind::boolean)
        arg = sol::make_object(lua_, value != 0.0f);
    else if (reg.kind == DebugKind::integer)
        arg = sol::make_object(lua_, static_cast<long long>(std::llround(value)));
    else
        arg = sol::make_object(lua_, value);
    const sol::protected_function_result r = reg.set(arg);
    return r.valid();
}

bool Cartridge::update(float dt) {
    if (!update_fn_.valid()) return true;
    lua_guard::BudgetScope guard;
    auto result = update_fn_(dt);
    if (!result.valid()) {
        sol::error err = result;
        error_ = std::string("cart error in update: ") + err.what();
        return false;
    }
    return true;
}

bool Cartridge::draw() {
    if (!draw_fn_.valid()) return true;
    return call_guard("draw", draw_fn_);
}

} // namespace phos
