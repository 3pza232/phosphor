#include "net/discovery.hpp"

#include "core/json_lite.hpp"
#include "platform/socket.hpp"
#include <algorithm>
#include <chrono>
#include <sstream>

namespace phos::net {

/// 一次完整的发现扫描：临时 UDP 广播查询，收应答到超时。阻塞版 discover() 与
/// 异步线程共用；stopped 置位时在 50ms 分片之间自检，关停不等人
std::vector<Net::Discovered> discover_scan(int discovery_port, int timeout_ms,
                                           const std::atomic<bool>* stopped) {
    std::vector<Net::Discovered> found;
    std::string err;
    net::Socket udp = net::udp_open(0, true, err);
    if (!udp.valid()) return found;

    std::ostringstream query;
    query << "{\"magic\":" << json::quote(kDiscoveryMagic) << ",\"q\":1}";
    const std::string payload = query.str();
    const int port = discovery_port > 0 ? discovery_port : 45454;
    net::udp_send_to(udp, "255.255.255.255", port, payload.data(),
                     static_cast<int>(payload.size()));
    net::udp_send_to(udp, "127.0.0.1", port, payload.data(), static_cast<int>(payload.size()));

    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
    while (std::chrono::steady_clock::now() < deadline) {
        if (stopped && stopped->load()) break;
        const auto remaining = std::chrono::duration_cast<std::chrono::milliseconds>(
                                   deadline - std::chrono::steady_clock::now())
                                   .count();
        if (remaining <= 0) break;
        const int slice = std::min<int>(static_cast<int>(remaining), 50);
        const net::SelectResult ready = net::select_wait({udp.native()}, {}, slice);
        if (ready.readable.empty()) continue;
        char buffer[1024];
        std::string from_ip;
        int from_port = 0;
        const int n = net::udp_recv_from(udp, from_ip, from_port, buffer, sizeof(buffer));
        if (n <= 0) continue;
        json::Object beacon;
        std::string parse_err;
        if (!beacon.parse(std::string(buffer, static_cast<size_t>(n)), parse_err)) continue;
        if (beacon.str("magic") != kDiscoveryMagic) continue;
        Net::Discovered entry;
        entry.name = beacon.str("name");
        entry.address = from_ip;
        entry.port = beacon.integer("port", 0);
        entry.players = beacon.integer("players", 0);
        entry.open = beacon.flag("open", true);  // 旧版主机没有这一项：按"可加入"算
        entry.session = beacon.str("session");
        entry.cart_id = beacon.str("cart");
        entry.cart_version = beacon.str("version");
        entry.protocol = beacon.integer("protocol", 0);
        if (entry.session.empty() || entry.protocol != Net::kProtocol ||
            entry.port < 1 || entry.port > 65535) continue;
        // A single room can respond through both loopback and LAN. Display names aren't identities.
        const bool dup = std::any_of(found.begin(), found.end(), [&](const Net::Discovered& d) {
            return d.session == entry.session;
        });
        if (!dup) found.push_back(std::move(entry));
    }
    return found;
}

} // namespace phos::net
