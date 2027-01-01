#include "api/net_api.hpp"

#include "api/host_api.hpp"
#include "api/inspect.hpp"
#include "api/lua_value.hpp"
#include "core/cart_info.hpp"
#include "core/json_lite.hpp"
#include "net/net.hpp"

#include <sol/sol.hpp>

#include <cmath>
#include <string>

namespace phos {

namespace {

#ifndef PHOS_OFFLINE
bool send(Net& engine, int to, const std::string& kind, const sol::optional<sol::object>& data) {
    if (!data) return engine.send(to, kind, {});
    const auto json = lua_message_json(*data, Net::kMaxDataBytes);
    return !json.empty() && engine.send(to, kind, json);
}
#endif

Net::Options read_options(const HostContext& host, const sol::optional<sol::table>& opts) {
    Net::Options options;
    if (host.cart_info) {
        options.cart_id = host.cart_info->id;
        options.cart_version = host.cart_info->version;
    }
    if (!opts) return options;
    const sol::table table = *opts;
    // 端口/对端数来自脚本：越界值丢弃、回退默认，免得把非法值塞进 socket 调用
    auto port_of = [&](const char* key, int fallback) {
        const double port = api::read_number(table, key, fallback);
        return port < 0 || port > 65535 ? fallback : static_cast<int>(port);
    };
    options.port = port_of("port", options.port);
    options.discovery_port = port_of("discovery_port", options.discovery_port);
    const double peers = api::read_number(table, "max_peers", options.max_peers);
    if (peers >= 1) options.max_peers = peers > 64 ? 64 : static_cast<int>(peers);
    options.session = table.get_or("session", std::string());
    sol::object name = table["name"];
    if (name.is<std::string>()) options.name = name.as<std::string>();
    sol::object discoverable = table["discoverable"];
    if (discoverable.is<bool>()) options.discoverable = discoverable.as<bool>();
    return options;
}

} // namespace

void register_net_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    sol::table net = phos.create_named("net");
    Net* engine = host.net;

    // 未接引擎（理论上不会发生）时给出安全空壳，卡带照常跑
    if (!engine) {
        net["host"] = [](sol::optional<sol::table>) { return false; };
        net["join"] = [](const std::string&, sol::optional<sol::table>) { return false; };
        net["join_async"] = [](const std::string&, sol::optional<sol::table>) { return false; };
        net["stop"] = []() {};
        net["status"] = []() { return std::string("off"); };
        net["error"] = []() { return std::string("networking unavailable"); };
        net["role"] = []() { return std::string("none"); };
        net["self_id"] = []() { return 0; };
        net["host_id"] = []() { return 0; };
        net["port"] = []() { return 0; };
        net["local_ip"] = []() { return std::string(); };
        net["connected"] = []() { return false; };
        net["peers"] = [&lua]() { return lua.create_table(); };
        net["send"] = [](int, const std::string&, sol::optional<sol::object>) { return false; };
        net["broadcast"] = [](const std::string&, sol::optional<sol::object>) { return false; };
        net["poll"] = [&lua]() { return lua.create_table(); };
        net["events"] = [&lua]() { return lua.create_table(); };
        net["discover"] = [&lua](sol::optional<double>) { return lua.create_table(); };
        net["discover_async"] = [](sol::optional<double>) { return false; };
        net["discover_poll"] = [&lua]() -> sol::object { return sol::nil; };
        net["discovering"] = []() { return false; };
        net["set_room"] = [](sol::optional<sol::table>) {};
        return;
    }

#ifndef PHOS_OFFLINE
    net["host"] = [engine, &host](sol::optional<sol::table> opts) {
        std::string err;
        return engine->host(read_options(host, opts), err);
    };
    net["join"] = [engine, &host](const std::string& address, sol::optional<sol::table> opts) {
        std::string err;
        return engine->join(address, read_options(host, opts), err);
    };
    // 异步连接：只发起，结果走事件（"connected" / "connect_failed"）。update() 里用这个
    net["join_async"] = [engine, &host](const std::string& address, sol::optional<sol::table> opts) {
        std::string err;
        return engine->join_async(address, read_options(host, opts), err);
    };
    net["stop"] = [engine]() { engine->stop(); };
    net["status"] = [engine]() { return engine->status(); };
    net["error"] = [engine]() { return engine->error(); };
    net["role"] = [engine]() -> std::string {
        if (engine->hosting()) return "host";
        const std::string status = engine->status();
        if (status == "connecting" || status == "connected") return "client";
        return "none";
    };
    net["self_id"] = [engine]() { return engine->self_id(); };
    net["host_id"] = [engine]() { return engine->host_id(); };
    net["port"] = [engine]() { return engine->port(); };
    net["local_ip"] = [engine]() { return engine->local_ip(); };
    net["connected"] = [engine]() { return engine->connected(); };

    net["peers"] = [engine, &lua]() {
        sol::table out = lua.create_table();
        int index = 1;
        for (const Net::PeerInfo& peer : engine->peers()) {
            sol::table entry = lua.create_table();
            entry["id"] = peer.id;
            entry["name"] = peer.name;
            entry["address"] = peer.address;
            entry["rtt_ms"] = peer.rtt_ms;
            out[index++] = entry;
        }
        return out;
    };

    net["send"] = [engine](int to, const std::string& kind, sol::optional<sol::object> data) {
        return send(*engine, to, kind, data);
    };
    net["broadcast"] = [engine](const std::string& kind, sol::optional<sol::object> data) {
        return send(*engine, 0, kind, data);
    };

    net["poll"] = [engine, &lua]() {
        sol::table out = lua.create_table();
        int index = 1;
        for (const Net::Message& message : engine->poll()) {
            sol::table entry = lua.create_table();
            entry["from"] = message.from;
            entry["kind"] = message.kind;
            if (message.data_json.empty()) {
                entry["data"] = lua.create_table();
            } else {
                json::Value value;
                std::string err;
                if (value.parse(message.data_json, err))
                    entry["data"] = json_value_to_lua(lua.lua_state(), value);
            }
            out[index++] = entry;
        }
        return out;
    };

    net["events"] = [engine, &lua]() {
        sol::table out = lua.create_table();
        int index = 1;
        for (const Net::Event& event : engine->poll_events()) {
            sol::table entry = lua.create_table();
            entry["type"] = event.type;
            entry["peer"] = event.peer;
            entry["name"] = event.name;
            if (!event.reason.empty()) entry["reason"] = event.reason;
            out[index++] = entry;
        }
        return out;
    };

    auto room_list = [&host, &lua](const std::vector<Net::Discovered>& rooms) {
        sol::table out = lua.create_table();
        int index = 1;
        for (const Net::Discovered& room : rooms) {
            if (host.cart_info && (room.cart_id != host.cart_info->id ||
                                   room.cart_version != host.cart_info->version)) continue;
            sol::table entry = lua.create_table();
            entry["session"] = room.session;
            entry["protocol"] = room.protocol;
            entry["cart_id"] = room.cart_id;
            entry["version"] = room.cart_version;
            entry["name"] = room.name;
            entry["address"] = room.address;
            entry["port"] = room.port;
            entry["players"] = room.players;
            entry["open"] = room.open;
            out[index++] = entry;
        }
        return out;
    };
    net["discover"] = [engine, room_list](sol::optional<double> seconds) {
        // 秒数来自脚本：NaN/负数/超大都会让 static_cast<int> 成 UB，先钳到 [0, 5]
        double s = seconds.value_or(0.5);
        if (!std::isfinite(s) || s < 0.0) s = 0.0;
        if (s > 5.0) s = 5.0;
        const int timeout_ms = static_cast<int>(s * 1000.0);
        return room_list(engine->discover(timeout_ms));
    };

    // 异步发现：update() 里安全（后台扫描，主线程只轮询结果）。同一时刻只允许一次在途，
    // 已有在途时返回 false；结果由 discover_poll() 取走（nil = 还没好，空表 = 找到 0 个）
    net["discover_async"] = [engine](sol::optional<double> seconds) {
        double s = seconds.value_or(0.6);
        if (!std::isfinite(s) || s < 0.0) s = 0.0;
        if (s > 5.0) s = 5.0;
        return engine->discover_async(static_cast<int>(s * 1000.0));
    };
    net["discover_poll"] = [engine, &lua, room_list]() -> sol::object {
        auto rooms = engine->poll_discovered();
        if (!rooms) return sol::nil;
        return sol::make_object(lua, room_list(*rooms));
    };
    net["discovering"] = [engine]() { return engine->discovering(); };

    // 更新房间对外广播（发现应答）：主机开局后 set_room({ open = false })，搜索方看到"游戏中"
    net["set_room"] = [engine](sol::optional<sol::table> opts) {
        if (!opts) return;
        sol::object name = (*opts)["name"];
        if (name.is<std::string>()) engine->set_room_name(name.as<std::string>());
        sol::object open = (*opts)["open"];
        if (open.is<bool>()) engine->set_room_open(open.as<bool>());
    };
#endif
}

} // namespace phos