#include "api/host_modules.hpp"
#include "api/host_api.hpp"
#include "api/lua_sandbox.hpp"
#include "api/lua_value.hpp"
#include "api/script_session.hpp"
#include "core/cart_info.hpp"
#include "core/log.hpp"
#include "core/version.hpp"

#include <sol/sol.hpp>
#include <cstdio>

namespace phos {

namespace {

/// 篮子文案 → Localized：字符串（中英同文）或 `{ zh = …, en = … }` 表。
/// 控制台按当前界面语言取一份，于是切换语言时篮子文案跟着变
Localized read_label(const sol::object& object) {
    const lua_sandbox::Localized read = lua_sandbox::read_localized(object);
    Localized out;
    out.zh = read.zh;
    out.en = read.en;
    return out;
}

/// 折叠分组路径：`"武器"` / `{ zh =, en = }` = 单层；数组 = 多层（每项又是一个标签）。
/// 缺省/空 = 顶层直接显示
std::vector<Localized> read_group_path(const sol::object& object) {
    std::vector<Localized> path;
    if (object.is<std::string>()) {
        path.push_back(read_label(object));
    } else if (object.is<sol::table>()) {
        const sol::table t = object.as<sol::table>();
        if (t["zh"].is<std::string>() || t["en"].is<std::string>()) {
            path.push_back(read_label(object));  // 单层本地化标签
        } else {
            for (size_t i = 1; i <= t.size(); ++i) path.push_back(read_label(t[i]));
        }
    }
    return path;
}

} // namespace

void register_runtime_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    // --- phos.debug（把卡带的可调参数交给 `~` 调试台做实时微调） ---
    // 三个注册入口：number（浮点滑条）/ integer（整数滑条）/ toggle（复选框）。
    // 参数形状相同：name（可 {zh,en}）+ get + set + opts（min / max / step / group）。
    // 注册随卡带生命周期；未挂卡带（无卡 / 宿主动画脚本）时安全无效
    sol::table debug = phos.create_named("debug");
    auto bind_debug = [&host](sol::table& t, const char* key, DebugKind kind) {
        t[key] = [&host, kind](sol::object name, sol::protected_function get,
                               sol::protected_function set, sol::optional<sol::table> opts) {
            if (!host.cart) return;
            float min = 0.0f, max = 1.0f, step = 0.01f;
            std::vector<Localized> group;
            if (opts) {
                const sol::table ot = *opts;
                min = static_cast<float>(api::read_number(ot, "min", min));
                max = static_cast<float>(api::read_number(ot, "max", max));
                step = static_cast<float>(api::read_number(ot, "step", step));
                group = read_group_path(ot["group"]);
            }
            host.cart->debug_register(read_label(name), std::move(group), kind, std::move(get),
                                      std::move(set), min, max, step);
        };
    };
    bind_debug(debug, "number", DebugKind::number);
    bind_debug(debug, "integer", DebugKind::integer);
    bind_debug(debug, "toggle", DebugKind::boolean);

    // --- phos.sys ---
    sol::table sys = phos.create_named("sys");
    sys["time"] = [&host]() { return host.time; };
    sys["fps"] = [&host]() { return host.fps; };
    // 当前逻辑帧号："每 N 帧做一次"不必自己数（与 state.query 的 frame 同源）
    sys["frame"] = [&host]() { return host.frame; };
    sys["random"] = [&host](int lo, int hi) {
        if (lo > hi) std::swap(lo, hi);
        return std::uniform_int_distribution<int>(lo, hi)(host.rng);
    };
    sys["seed"] = [&host](unsigned n) { host.rng.seed(n); };
    // 卡带文案属于卡带内容，主机只告诉它"现在是什么语言"，怎么翻译由卡带自己决定
    sys["language"] = [&host]() { return host.language; };
    sys["log"] = [](const std::string& msg) {
        std::printf("[cart] %s\n", msg.c_str());
        log::info("[cart] " + msg);  // 卡带日志同样落盘，便于与实际帧号对齐
    };
    sys["version"] = []() { return kVersion; };
    sys["product"] = []() { return kProductName; };
    // 卡带接管 Esc：true 时主机不再把 Esc 当暂停/返回，而是作为普通键交给卡带
    // （phos.input.pressed("escape")）。默认 false（Esc 仍是主机保留键）。
    // 用途：卡带需要在某些状态下自定义 Esc 行为（例如打开自己的菜单），而非触发主机暂停
    sys["capture_escape"] = [&host](bool on) {
        if (host.capture_escape) *host.capture_escape = on;
        return on;
    };

    // --- phos.observe：给 agent 的声明式观测表 ---
    // 每个字段可以是值，也可以是函数（每次 state.query 时求值）；比手写 debug_state
    // 少一份"快照会过期"的维护。老写法 debug_state() 仍优先，两者可共存一个迁移周期
    phos["observe"] = [&host](sol::table spec) {
        if (host.cart) host.cart->set_observe(spec);
    };

    // --- phos.cart：卡带自己的身份（来自 manifest.lua） ---
    // 有了它，卡带不必把标题之类的身份再抄一份到 Lua 里：作者在 manifest.lua 改
    // `name`，标题画面与关于页立刻跟着变。取一次存起来即可，别每帧调用
    sol::table cart = phos.create_named("cart");
    cart["info"] = [&host, &lua]() {
        sol::table out = lua.create_table();
        const CartInfo* info = host.cart_info;  // 未插卡（主机脚本）时为空
        out["id"] = info ? info->id : std::string();
        out["name"] = info ? info->name.get(host.language == "en") : std::string();
        out["version"] = info ? info->version : std::string();
        out["author"] = info ? info->author : std::string();
        // 简介是身份里唯一需要本地化的字段：按当前界面语言取（英文缺失时回落中文）
        out["desc"] = info ? info->desc.get(host.language == "en") : std::string();
        return out;
    };
}

} // namespace phos
