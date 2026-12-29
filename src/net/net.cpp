#include "net/net.hpp"

#include "core/json_lite.hpp"
#include "core/log.hpp"
#include "platform/socket.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstring>
#include <deque>
#include <map>
#include <mutex>
#include <sstream>
#include <system_error>
#include <thread>

namespace phos {

namespace {

constexpr int kRecvChunk = 4096;
constexpr int kMaxFrame = 16 * 1024;      // 单帧上限：坏客户端不能撑爆内存
constexpr size_t kMaxQueued = 1024;       // 每类跨线程队列的消息条数上限
constexpr size_t kMaxBacklog = 1024 * 1024;  // 单个慢连接的待发送字节上限
constexpr int kSelectTimeoutMs = 20;      // select 超时：够短以保响应，够长以省 CPU
constexpr int kPingIntervalMs = 1000;     // 心跳间隔（同时算 RTT、判掉线）
constexpr int kPeerTimeoutMs = 5000;      // 连续这么久没心跳就判掉线
constexpr const char* kMagic = "PHOSPT";  // 发现报文标识

constexpr int kHostId = 1;                // 主机对端 id 恒为 1

template<class Task>
bool launch(std::thread& thread, Task task, std::string& error) {
    try {
        thread = std::thread(std::move(task));
        return true;
    } catch (const std::system_error& e) {
        error = e.what();
        return false;
    }
}

void append_u32_be(std::string& out, std::uint32_t value) {
    out.push_back(static_cast<char>((value >> 24) & 0xFF));
    out.push_back(static_cast<char>((value >> 16) & 0xFF));
    out.push_back(static_cast<char>((value >> 8) & 0xFF));
    out.push_back(static_cast<char>(value & 0xFF));
}

std::uint32_t read_u32_be(const unsigned char* p) {
    return (static_cast<std::uint32_t>(p[0]) << 24) | (static_cast<std::uint32_t>(p[1]) << 16) |
           (static_cast<std::uint32_t>(p[2]) << 8) | static_cast<std::uint32_t>(p[3]);
}

/// [uint32 大端长度][载荷]
std::string make_frame(const std::string& payload) {
    std::string frame;
    frame.reserve(payload.size() + 4);
    append_u32_be(frame, static_cast<std::uint32_t>(payload.size()));
    frame += payload;
    return frame;
}

/// 信封（第一段）与数据（第二段）用换行分隔：信封是紧凑 JSON（无裸换行），
/// 数据段可以含数组/嵌套——原样透传，不做二次解析。
std::string make_payload(const std::string& envelope_json, const std::string& data_json) {
    return envelope_json + "\n" + data_json;
}

} // namespace

struct Net::Impl {
    enum class Role { off, hosting, connecting, connected };

    struct Peer {
        int id = 0;
        net::Socket sock;
        std::string name;
        std::string address;
        std::string inbuf;                  // 接收分帧缓冲
        std::vector<unsigned char> outbuf;  // 待发送字节
        bool send_failed = false;
        bool hello = false;                 // 是否已完成握手
        double rtt_ms = -1.0;
        std::uint32_t ping_seq = 0;
        bool ping_pending = false;
        std::chrono::steady_clock::time_point ping_sent{};
        std::chrono::steady_clock::time_point last_seen{};
    };
    struct Out {
        int to = 0;
        std::string kind;
        std::string data;
    };

    Options opts;
    // role / self_id 会被 worker（握手完成）与主线程（status/connected）同时读写：用原子
    std::atomic<Role> role{Role::off};
    std::atomic<int> self_id{0};
    int local_port = 0;
    // 房间对外广播的信息（发现应答用）：可被主机在开局时改（open=false）
    mutable std::mutex room_mtx;
    std::string room_name;
    bool room_open = true;

    // worker 独占：连接与缓冲
    net::Socket listener;
    net::Socket udp;
    // 唤醒套接字：主线程 send 入队后往它写一个字节，把卡在 select 里的 worker 立刻叫醒。
    // 没有它，入队的包最多要等一个 kSelectTimeoutMs 才上路；对"每帧都要往对端发一次"
    // 这类延迟敏感用法，这点延迟可能超过一个逻辑帧，表现为周期性掉帧。超时此时退化为空闲兜底。
    net::Socket wake;
    int wake_port = 0;
    std::map<int, Peer> conns;     // 主机：各客人；客人：{1: 主机}
    int next_id = 2;

    std::thread worker;
    std::atomic<bool> running{false};

    // 异步发现：同一时刻只允许一次在途；结果由主线程 poll_discovered() 取走
    std::thread disc_thread;
    std::atomic<bool> disc_running{false};
    std::atomic<bool> disc_stop{false};
    std::mutex disc_mtx;
    std::vector<Discovered> disc_result;
    bool disc_ready = false;

    // 异步 join：后台线程做 TCP 连接（主线程不阻塞），结果由 tick() 落地
    std::thread join_thread;
    std::atomic<bool> joining{false};
    std::mutex join_mtx;
    net::Socket join_socket;
    std::string join_error;
    bool join_done = false;
    std::string join_address;

    // 主线程可见快照
    mutable std::mutex state_mtx;
    std::string last_error;
    std::map<int, PeerInfo> peer_snapshot;

    std::mutex in_mtx;
    std::deque<Message> incoming;
    std::mutex ev_mtx;
    std::deque<Event> events;
    std::mutex out_mtx;
    std::deque<Out> outgoing;

    // ---- 主线程可见快照维护（worker 调用，持 state_mtx） ----
    void refresh_snapshot() {
        std::lock_guard<std::mutex> lock(state_mtx);
        peer_snapshot.clear();
        for (const auto& [id, peer] : conns) {
            if (id == self_id) continue;
            PeerInfo info;
            info.id = id;
            info.name = peer.name;
            info.address = peer.address;
            info.rtt_ms = peer.rtt_ms;
            peer_snapshot[id] = info;
        }
    }
    void set_error(const std::string& message) {
        std::lock_guard<std::mutex> lock(state_mtx);
        last_error = message;
    }
    void push_message(int from, const std::string& kind, const std::string& data) {
        std::lock_guard<std::mutex> lock(in_mtx);
        if (incoming.size() >= kMaxQueued) incoming.pop_front();
        incoming.push_back(Message{from, kind, data});
    }
    void push_event(const std::string& type, int peer, const std::string& name,
                    const std::string& reason = {}) {
        std::lock_guard<std::mutex> lock(ev_mtx);
        if (events.size() >= kMaxQueued) events.pop_front();
        events.push_back(Event{type, peer, name, reason});
    }

    // ---- 发送 ----
    void queue_to(Peer& peer, const std::string& payload) {
        if (peer.send_failed) return;
        const std::string frame = make_frame(payload);
        size_t sent = 0;
        // 旧帧只写出一半时，新帧必须排在它后面，否则接收端无法再正确分帧。
        while (peer.outbuf.empty() && sent < frame.size()) {
            const int n = net::send_some(peer.sock, frame.data() + sent,
                                         static_cast<int>(frame.size() - sent));
            if (n < 0) {
                peer.send_failed = true;
                return;
            }
            if (n == 0) break;
            sent += static_cast<size_t>(n);
        }
        if (peer.outbuf.size() + frame.size() - sent > kMaxBacklog) {
            peer.send_failed = true;
            return;
        }
        if (sent < frame.size()) {
            peer.outbuf.insert(peer.outbuf.end(), frame.begin() + static_cast<long>(sent),
                               frame.end());
        }
    }

    void broadcast_raw(int except_id, const std::string& payload) {
        for (auto& [id, peer] : conns) {
            if (id == except_id || !peer.hello) continue;
            queue_to(peer, payload);
        }
    }

    // 主线程入队后叫醒 worker（见 wake 成员注释）。非阻塞、幂等：多叫一次只是多读一个字节
    void wake_worker() {
        if (wake.valid() && wake_port > 0) {
            const char one = 1;
            net::udp_send_to(wake, "127.0.0.1", wake_port, &one, 1);
        }
    }

    // ---- 信封处理 ----
    std::string route_msg_envelope(int from, int to, const std::string& kind) {
        std::ostringstream env;
        env << "{\"t\":\"msg\",\"from\":" << from << ",\"k\":" << json::quote(kind) << "}";
        return env.str();
    }

    void forward_from(int from, int to, const std::string& kind, const std::string& data) {
        if (to == 0) {
            // 广播给除发送者外的所有人
            for (auto& [id, peer] : conns) {
                if (id == from || !peer.hello || id == self_id) continue;
                queue_to(peer, make_payload(route_msg_envelope(from, 0, kind), data));
            }
            if (from != self_id) push_message(from, kind, data);
        } else if (to == self_id || to == kHostId) {
            push_message(from, kind, data);  // 发给主机（本机）或自己
        } else {
            const auto it = conns.find(to);
            if (it != conns.end() && it->second.hello) {
                queue_to(it->second, make_payload(route_msg_envelope(from, to, kind), data));
            }
        }
    }

    void handle_envelope(int peer_id, const std::string& payload) {
        const size_t split = payload.find('\n');
        const std::string envelope = split == std::string::npos ? payload : payload.substr(0, split);
        const std::string data = split == std::string::npos ? std::string() : payload.substr(split + 1);

        json::Object env;
        std::string err;
        if (!env.parse(envelope, err)) {
            log::warn("net: bad envelope dropped: " + err);
            return;
        }
        const std::string type = env.str("t");

        if (type == "hello" && role == Role::hosting) {
            auto it = conns.find(peer_id);
            if (it == conns.end()) return;
            // 对端在收到 welcome 前会反复发 hello（丢包兜底）。这里只补发 welcome，
            // 不再广播 peer_add、不再重报 connected——否则每重发一次就多一条重复事件
            if (it->second.hello) {
                std::ostringstream again;
                again << "{\"t\":\"welcome\",\"id\":" << peer_id << "}";
                queue_to(it->second, make_payload(again.str(), ""));
                return;
            }
            it->second.name = env.str("name", "player");
            it->second.hello = true;
            // 告知对方它的 id
            {
                std::ostringstream welcome;
                welcome << "{\"t\":\"welcome\",\"id\":" << peer_id << "}";
                queue_to(it->second, make_payload(welcome.str(), ""));
            }
            // 向全体广播新客人，并把已有客人告诉新客人
            {
                std::ostringstream add;
                add << "{\"t\":\"peer_add\",\"id\":" << peer_id << ",\"name\":"
                    << json::quote(it->second.name) << "}";
                broadcast_raw(peer_id, make_payload(add.str(), ""));
            }
            for (auto& [id, peer] : conns) {
                if (id == peer_id || !peer.hello || id == kHostId) continue;
                std::ostringstream add;
                add << "{\"t\":\"peer_add\",\"id\":" << id << ",\"name\":"
                    << json::quote(peer.name) << "}";
                queue_to(it->second, make_payload(add.str(), ""));
            }
            push_event("connected", peer_id, it->second.name);
            refresh_snapshot();
            return;
        }
        if (type == "welcome" && role == Role::connecting) {
            self_id = env.integer("id", 0);
            role = Role::connected;
            if (auto it = conns.find(kHostId); it != conns.end()) it->second.hello = true;
            push_event("connected", kHostId, "host");
            refresh_snapshot();
            return;
        }
        if (type == "peer_add" && role == Role::connected) {
            const int id = env.integer("id", 0);
            if (id <= kHostId || id == self_id) return;
            Peer peer;
            peer.id = id;
            peer.name = env.str("name", "player");
            peer.hello = true;
            peer.last_seen = std::chrono::steady_clock::now();
            conns[id] = std::move(peer);
            push_event("connected", id, conns[id].name);
            refresh_snapshot();
            return;
        }
        if (type == "peer_remove" && role == Role::connected) {
            const int id = env.integer("id", 0);
            if (id <= kHostId) return;  // 主机连接的生存期只由实际 socket 决定
            if (auto it = conns.find(id); it != conns.end()) {
                push_event("disconnected", id, it->second.name);
                conns.erase(it);
                refresh_snapshot();
            }
            return;
        }
        if (type == "msg") {
            if (role == Role::hosting) {
                const int to = env.integer("to", 0);
                forward_from(peer_id, to, env.str("k"), data);
            } else {
                push_message(env.integer("from", 0), env.str("k"), data);
            }
            return;
        }
        if (type == "ping") {
            std::ostringstream pong;
            pong << "{\"t\":\"pong\",\"seq\":" << env.integer("seq", 0) << "}";
            if (auto it = conns.find(peer_id); it != conns.end())
                queue_to(it->second, make_payload(pong.str(), ""));
            return;
        }
        if (type == "pong") {
            if (auto it = conns.find(peer_id); it != conns.end() && it->second.ping_pending) {
                const auto elapsed = std::chrono::steady_clock::now() - it->second.ping_sent;
                it->second.rtt_ms =
                    std::chrono::duration<double, std::milli>(elapsed).count();
                it->second.ping_pending = false;
            }
            return;
        }
        // 其余类型忽略
    }

    void drop_peer(int id, bool notify) {
        const auto it = conns.find(id);
        if (it == conns.end()) return;
        const std::string name = it->second.name;
        net::shutdown_socket(it->second.sock);
        it->second.sock.close();
        conns.erase(it);
        if (role == Role::hosting) {
            std::ostringstream rem;
            rem << "{\"t\":\"peer_remove\",\"id\":" << id << "}";
            broadcast_raw(id, make_payload(rem.str(), ""));
        } else if (id == kHostId) {
            // 客人只有一条真实连接。失去房主后其余对端也不再可达。
            const bool handshake = role == Role::connecting;
            conns.clear();
            self_id = 0;
            refresh_snapshot();
            running.store(false);
            if (handshake) set_error("host closed during handshake");
            role = Role::off;
            if (handshake) push_event("connect_failed", 0, name, "host closed during handshake");
            else push_event("disconnected", id, name);
            return;
        }
        if (notify) push_event("disconnected", id, name);
        refresh_snapshot();
    }

    void read_peer(Peer& peer) {
        unsigned char buffer[kRecvChunk];
        const int n = net::recv_some(peer.sock, buffer, kRecvChunk);
        if (n == 0) {
            drop_peer(peer.id, role != Role::connecting);
            return;
        }
        if (n == -2) return;  // 假就绪（select 说可读却无数据）：跳过，别当掉线
        if (n < 0) {
            drop_peer(peer.id, role != Role::connecting);
            return;
        }
        peer.last_seen = std::chrono::steady_clock::now();
        peer.inbuf.append(reinterpret_cast<char*>(buffer), static_cast<size_t>(n));

        // 分帧
        while (peer.inbuf.size() >= 4) {
            const auto* p = reinterpret_cast<const unsigned char*>(peer.inbuf.data());
            const std::uint32_t len = read_u32_be(p);
            if (len == 0 || len > kMaxFrame) {
                log::warn("net: frame length out of range; dropping peer");
                drop_peer(peer.id, true);
                return;
            }
            if (peer.inbuf.size() < 4 + len) break;
            const std::string payload = peer.inbuf.substr(4, len);
            peer.inbuf.erase(0, 4 + len);
            const int id = peer.id;
            handle_envelope(id, payload);
            // handle_envelope 可能移除了这个 peer（peer 引用失效）：重新查找
            if (conns.find(id) == conns.end()) return;
        }
    }

    void drain_outgoing(std::deque<Out>& batch) {
        {
            std::lock_guard<std::mutex> lock(out_mtx);
            if (outgoing.empty()) return;
            batch.swap(outgoing);
        }
        for (const Out& out : batch) {
            if (role == Role::hosting) {
                forward_from(self_id, out.to, out.kind, out.data);
            } else if (role == Role::connected) {
                if (out.to == self_id) {
                    push_message(self_id, out.kind, out.data);
                    continue;
                }
                auto it = conns.find(kHostId);
                if (it == conns.end()) continue;
                std::ostringstream env;
                env << "{\"t\":\"msg\",\"to\":" << out.to << ",\"k\":" << json::quote(out.kind)
                    << "}";
                queue_to(it->second, make_payload(env.str(), out.data));
            }
        }
        batch.clear();
    }

    void tick_pings() {
        const auto now = std::chrono::steady_clock::now();
        for (auto& [id, peer] : conns) {
            // 只对**真正建立连接**的对端做心跳/判超时。星型拓扑里客人也会从 peer_add 得知
            // 其他客人，那些"已知对端"没有自己的 socket（消息经主机转发）；对它们发心跳
            // 永远收不到 pong，只会被误判掉线。读写循环同理，都按有没有 socket 区分。
            if (!peer.sock.valid()) continue;
            if (!peer.hello) continue;
            if (peer.ping_pending) {
                if (now - peer.ping_sent > std::chrono::milliseconds(kPeerTimeoutMs)) {
                    log::warn("net: peer " + std::to_string(id) + " timed out");
                    drop_peer(id, true);
                    return;  // conns 已变，下一轮再处理
                }
                continue;
            }
            if (now - peer.last_seen < std::chrono::milliseconds(kPingIntervalMs)) continue;
            peer.ping_seq += 1;
            peer.ping_pending = true;
            peer.ping_sent = now;
            std::ostringstream ping;
            ping << "{\"t\":\"ping\",\"seq\":" << peer.ping_seq << "}";
            queue_to(peer, make_payload(ping.str(), ""));
        }
    }

    void handle_udp() {
        char buffer[1024];
        std::string from_ip;
        int from_port = 0;
        const int n = net::udp_recv_from(udp, from_ip, from_port, buffer, sizeof(buffer));
        if (n <= 0) return;
        json::Object query;
        std::string err;
        if (!query.parse(std::string(buffer, static_cast<size_t>(n)), err)) return;
        if (query.str("magic") != kMagic) return;
        if (query.integer("q", 0) != 1 || !opts.discoverable) return;

        int players = 1;
        for (const auto& [id, peer] : conns)
            if (peer.hello) players += 1;
        std::string room_name;
        bool room_open = true;
        {
            std::lock_guard<std::mutex> lock(room_mtx);
            room_name = this->room_name;
            room_open = this->room_open;
        }
        std::ostringstream beacon;
        beacon << "{\"magic\":" << json::quote(kMagic) << ",\"name\":" << json::quote(room_name)
               << ",\"port\":" << opts.port << ",\"players\":" << players
               << ",\"open\":" << (room_open ? "true" : "false") << "}";
        const std::string payload = beacon.str();
        net::udp_send_to(udp, from_ip, from_port, payload.data(),
                         static_cast<int>(payload.size()));
    }

    void worker_loop() {
        using clock = std::chrono::steady_clock;
        auto next_ping = clock::now();

        std::vector<net::socket_t> reads, writes;
        std::vector<int> readable_ids, writable_ids;
        std::deque<Out> batch;
        while (running.load()) {
            reads.clear();
            writes.clear();
            if (role == Role::hosting && listener.valid()) reads.push_back(listener.native());
            if (role == Role::hosting && udp.valid()) reads.push_back(udp.native());
            if (wake.valid()) reads.push_back(wake.native());
            for (auto& [id, peer] : conns) {
                if (!peer.sock.valid()) continue;
                reads.push_back(peer.sock.native());
                if (!peer.outbuf.empty()) writes.push_back(peer.sock.native());
            }

            const net::SelectResult ready = net::select_wait(reads, writes, kSelectTimeoutMs);
            if (!running.load()) break;

            // 唤醒字节：只为把这次循环立刻拉起来 drain outgoing，读掉即可
            if (wake.valid() &&
                std::find(ready.readable.begin(), ready.readable.end(), wake.native()) !=
                    ready.readable.end()) {
                char drain[64];
                std::string from_ip;
                int from_port = 0;
                while (net::udp_recv_from(wake, from_ip, from_port, drain, sizeof(drain)) > 0) {}
            }

            // 客人：连上后第一件事是发 hello
            if (role == Role::connecting) {
                if (auto it = conns.find(kHostId); it != conns.end() && !it->second.hello) {
                    std::ostringstream hello;
                    hello << "{\"t\":\"hello\",\"name\":" << json::quote(opts.name) << "}";
                    queue_to(it->second, make_payload(hello.str(), ""));
                    it->second.last_seen = clock::now();
                }
            }

            // 新连接
            if (role == Role::hosting && listener.valid() &&
                std::find(ready.readable.begin(), ready.readable.end(), listener.native()) !=
                    ready.readable.end()) {
                while (running.load()) {
                    std::string err;
                    net::Socket client = net::tcp_accept(listener, err);
                    if (!client.valid()) {
                        if (!err.empty()) log::warn("net: accept: " + err);
                        break;
                    }
                    if (static_cast<int>(conns.size()) >= opts.max_peers) {
                        log::warn("net: room full, rejecting a connection");
                        continue;  // client 析构即关闭
                    }
                    Peer peer;
                    peer.id = next_id++;
                    peer.sock = std::move(client);
                    peer.address = "?";
                    peer.last_seen = clock::now();
                    conns[peer.id] = std::move(peer);
                }
            }

            // 发现查询
            if (role == Role::hosting && udp.valid() &&
                std::find(ready.readable.begin(), ready.readable.end(), udp.native()) !=
                    ready.readable.end()) {
                handle_udp();
            }

            // 读对端
            readable_ids.clear();
            for (const auto& [id, peer] : conns) {
                if (peer.sock.valid() &&
                    std::find(ready.readable.begin(), ready.readable.end(), peer.sock.native()) !=
                        ready.readable.end()) {
                    readable_ids.push_back(id);
                }
            }
            for (int id : readable_ids) {
                const auto it = conns.find(id);
                if (it != conns.end()) read_peer(it->second);
            }

            // 写对端。send 出错即 drop_peer，而 drop_peer 会改 conns —— 与读对端同理，
            // 先把候选 id 收进列表再逐个查表处理；直接在范围 for 里 erase 会让迭代器失效
            writable_ids.clear();
            for (const auto& [id, peer] : conns) {
                if (!peer.sock.valid()) continue;  // 已知对端（无连接）不在这里发
                if (peer.outbuf.empty()) continue;
                if (std::find(ready.writable.begin(), ready.writable.end(), peer.sock.native()) ==
                    ready.writable.end()) {
                    continue;
                }
                writable_ids.push_back(id);
            }
            for (int id : writable_ids) {
                auto it = conns.find(id);
                if (it == conns.end()) continue;
                const int n = net::send_some(it->second.sock, it->second.outbuf.data(),
                                             static_cast<int>(it->second.outbuf.size()));
                if (n > 0) {
                    it->second.outbuf.erase(it->second.outbuf.begin(),
                                            it->second.outbuf.begin() + n);
                } else if (n < 0) {
                    drop_peer(id, true);
                }
            }

            drain_outgoing(batch);

            if (clock::now() >= next_ping) {
                next_ping = clock::now() + std::chrono::milliseconds(kPingIntervalMs);
                tick_pings();
            }
            // 转发与广播可能正在遍历 conns，发送失败统一延后到轮末摘除。
            writable_ids.clear();
            for (const auto& [id, peer] : conns)
                if (peer.send_failed) writable_ids.push_back(id);
            for (int id : writable_ids) drop_peer(id, true);
        }
    }

    bool start_worker(std::string& error) {
        if (!wake.valid()) {
            std::string wake_err;
            wake = net::udp_open(0, false, wake_err);
            wake_port = wake.valid() ? net::udp_local_port(wake) : 0;
        }
        running.store(true);
        if (launch(worker, [this] { worker_loop(); }, error)) return true;
        reset();
        set_error(error);
        return false;
    }

    void reset() {
        running.store(false);
        // conns 归 worker 独占。停机时也不能与接入、断线并发遍历，复用发送唤醒通道。
        wake_worker();
        if (worker.joinable()) worker.join();
        disc_stop.store(true);
        if (disc_thread.joinable()) disc_thread.join();
        disc_running.store(false);
        {
            std::lock_guard<std::mutex> lock(disc_mtx);
            disc_ready = false;
            disc_result.clear();
        }
        // 异步 join：后台 tcp_connect 最多等 1.5s；关停时把它等完再关句柄
        joining.store(false);
        if (join_thread.joinable()) join_thread.join();
        {
            std::lock_guard<std::mutex> lock(join_mtx);
            join_socket.close();
            join_done = false;
            join_error.clear();
        }
        listener.close();
        udp.close();
        wake.close();
        wake_port = 0;
        for (auto& [id, peer] : conns) peer.sock.close();
        conns.clear();
        next_id = 2;
        {
            std::lock_guard<std::mutex> lock(state_mtx);
            peer_snapshot.clear();
            last_error.clear();
        }
        {
            std::lock_guard<std::mutex> lock(in_mtx);
            incoming.clear();
        }
        {
            std::lock_guard<std::mutex> lock(ev_mtx);
            events.clear();
        }
        {
            std::lock_guard<std::mutex> lock(out_mtx);
            outgoing.clear();
        }
        role = Role::off;
        opts = {};
        self_id = 0;
        local_port = 0;
    }
};

Net::Net() : impl_(std::make_unique<Impl>()) {}

Net::~Net() { stop(); }

bool Net::host(const Options& opts, std::string& err) {
    stop();
    impl_->opts = opts;
    impl_->listener = net::tcp_listen("0.0.0.0", opts.port, opts.max_peers, err);
    if (!impl_->listener.valid()) {
        impl_->role = Impl::Role::off;
        impl_->set_error(err);
        return false;
    }
    if (opts.discoverable) {
        std::string udp_err;
        impl_->udp = net::udp_open(opts.discovery_port, true, udp_err);
        if (!impl_->udp.valid()) {
            // 发现不可用不算致命：房间仍可手动加入
            log::warn("net: discovery unavailable: " + udp_err);
        }
    }
    impl_->role = Impl::Role::hosting;
    impl_->self_id = kHostId;
    impl_->local_port = opts.port;
    {
        std::lock_guard<std::mutex> lock(impl_->room_mtx);
        impl_->room_name = opts.name;
        impl_->room_open = true; // 新开的房默认可加入；开局时由卡带置 false
    }
    if (!impl_->start_worker(err)) return false;
    log::info("net: hosting on port " + std::to_string(opts.port) + " as " + opts.name);
    return true;
}

bool Net::join(const std::string& address, const Options& opts, std::string& err) {
    stop();
    impl_->opts = opts;
    net::Socket sock = net::tcp_connect(address, opts.port, 3000, err);
    if (!sock.valid()) {
        impl_->role = Impl::Role::off;
        impl_->set_error(err);
        return false;
    }
    Impl::Peer host_peer;
    host_peer.id = kHostId;
    host_peer.sock = std::move(sock);
    host_peer.address = address;
    host_peer.last_seen = std::chrono::steady_clock::now();
    impl_->conns[kHostId] = std::move(host_peer);
    impl_->role = Impl::Role::connecting;
    impl_->local_port = opts.port;
    if (!impl_->start_worker(err)) return false;
    log::info("net: joining " + address + ":" + std::to_string(opts.port) + " as " + opts.name);
    return true;
}

bool Net::join_async(const std::string& address, const Options& opts, std::string& err) {
    if (!impl_) return false;
    if (impl_->role != Impl::Role::off || impl_->joining.load()) {
        err = "net is busy";
        return false;
    }
    // 客人断线后 worker 自行退出，重新加入之前由主线程收回它。
    if (impl_->worker.joinable()) impl_->reset();
    impl_->joining.store(true);
    impl_->set_error({});
    impl_->opts = opts;
    impl_->local_port = opts.port;
    impl_->role = Impl::Role::connecting;
    {
        std::lock_guard<std::mutex> lock(impl_->join_mtx);
        impl_->join_socket.close();
        impl_->join_error.clear();
        impl_->join_done = false;
    }
    impl_->join_address = address;
    auto connect = [this, address, opts] {
        std::string connect_err;
        // 连接超时 1.5s：后台线程里等，主线程照常跑帧；FAIL 时不至于关服等太久
        net::Socket sock = net::tcp_connect(address, opts.port, 1500, connect_err);
        {
            std::lock_guard<std::mutex> lock(impl_->join_mtx);
            impl_->join_socket = std::move(sock);
            impl_->join_error = connect_err;
            impl_->join_done = true;
        }
        impl_->joining.store(false);
    };
    if (!launch(impl_->join_thread, std::move(connect), err)) {
        impl_->joining.store(false);
        impl_->role = Impl::Role::off;
        impl_->set_error(err);
        return false;
    }
    log::info("net: joining (async) " + address + ":" + std::to_string(opts.port));
    return true;
}

void Net::tick() {
    if (!impl_ || !impl_->join_thread.joinable()) return;
    net::Socket sock;
    std::string err;
    {
        std::lock_guard<std::mutex> lock(impl_->join_mtx);
        if (!impl_->join_done) return;
        impl_->join_done = false;
        sock = std::move(impl_->join_socket);
        err = impl_->join_error;
    }
    if (impl_->join_thread.joinable()) impl_->join_thread.join();

    if (!sock.valid()) {
        impl_->set_error(err);
        impl_->role = Impl::Role::off;
        impl_->push_event("connect_failed", 0, impl_->join_address, err);
        return;
    }
    Impl::Peer host_peer;
    host_peer.id = kHostId;
    host_peer.sock = std::move(sock);
    host_peer.address = impl_->join_address;
    host_peer.last_seen = std::chrono::steady_clock::now();
    impl_->conns[kHostId] = std::move(host_peer);
    impl_->role = Impl::Role::connecting;
    if (!impl_->start_worker(err))
        impl_->push_event("connect_failed", 0, impl_->join_address, err);
}

void Net::stop() {
    if (!impl_) return;
    impl_->reset();
}

std::string Net::status() const {
    switch (impl_->role.load()) {
        case Impl::Role::hosting: return "hosting";
        case Impl::Role::connecting: return "connecting";
        case Impl::Role::connected: return "connected";
        case Impl::Role::off:
            std::lock_guard<std::mutex> lock(impl_->state_mtx);
            return impl_->last_error.empty() ? "off" : "error";
    }
    return "off";
}

std::string Net::error() const {
    std::lock_guard<std::mutex> lock(impl_->state_mtx);
    return impl_->last_error;
}

bool Net::hosting() const { return impl_->role == Impl::Role::hosting; }

bool Net::connected() const {
    return impl_->role == Impl::Role::hosting || impl_->role == Impl::Role::connected;
}

int Net::self_id() const { return impl_->self_id; }

int Net::host_id() const {
    return impl_->role == Impl::Role::off ? 0 : kHostId;
}

int Net::port() const { return impl_->role == Impl::Role::off ? 0 : impl_->local_port; }

std::string Net::local_ip() const { return net::local_address(); }

std::vector<Net::PeerInfo> Net::peers() const {
    std::lock_guard<std::mutex> lock(impl_->state_mtx);
    std::vector<PeerInfo> out;
    out.reserve(impl_->peer_snapshot.size());
    for (const auto& [id, info] : impl_->peer_snapshot) out.push_back(info);
    return out;
}

bool Net::send(int to, const std::string& kind, const std::string& data_json) {
    if (impl_->role == Impl::Role::off || impl_->role == Impl::Role::connecting) return false;
    if (kind.rfind("net.", 0) == 0) return false;  // 保留前缀
    if (data_json.size() > kMaxFrame - 256 || kind.size() > kMaxFrame) return false;
    // 短类型名即使逐字节转义也能放进预留区。长名称按实际编码检查，留足路由字段。
    if (kind.size() > 31 && json::quote(kind).size() + data_json.size() + 64 > kMaxFrame)
        return false;
    {
        std::lock_guard<std::mutex> lock(impl_->out_mtx);
        if (impl_->outgoing.size() >= kMaxQueued) return false;
        impl_->outgoing.push_back(Impl::Out{to, kind, data_json});
    }
    impl_->wake_worker();  // 立刻叫醒 worker 去发，别等 select 超时（见 wake 成员注释）
    return true;
}

std::vector<Net::Message> Net::poll() {
    std::vector<Message> out;
    std::lock_guard<std::mutex> lock(impl_->in_mtx);
    out.reserve(impl_->incoming.size());
    while (!impl_->incoming.empty()) {
        out.push_back(std::move(impl_->incoming.front()));
        impl_->incoming.pop_front();
    }
    return out;
}

std::vector<Net::Event> Net::poll_events() {
    std::vector<Event> out;
    std::lock_guard<std::mutex> lock(impl_->ev_mtx);
    out.reserve(impl_->events.size());
    while (!impl_->events.empty()) {
        out.push_back(std::move(impl_->events.front()));
        impl_->events.pop_front();
    }
    return out;
}

namespace {

/// 一次完整的发现扫描：临时 UDP 广播查询，收应答到超时。阻塞版 discover() 与
/// 异步线程共用；stopped 置位时在 50ms 分片之间自检，关停不等人
std::vector<Net::Discovered> discover_scan(int discovery_port, int timeout_ms,
                                           const std::atomic<bool>* stopped) {
    std::vector<Net::Discovered> found;
    std::string err;
    net::Socket udp = net::udp_open(0, true, err);
    if (!udp.valid()) return found;

    std::ostringstream query;
    query << "{\"magic\":" << json::quote(kMagic) << ",\"q\":1}";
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
        if (beacon.str("magic") != kMagic) continue;
        Net::Discovered entry;
        entry.name = beacon.str("name");
        entry.address = from_ip;
        entry.port = beacon.integer("port", 0);
        entry.players = beacon.integer("players", 0);
        entry.open = beacon.flag("open", true);  // 旧版主机没有这一项：按"可加入"算
        // 去重按 **name + port**（房间身份），不按来源 IP：同一台主机会同时收到
        // 广播查询与回环查询，各答一次——两次来源 IP 不同，但房间名与端口一样
        const bool dup = std::any_of(found.begin(), found.end(),
                                     [&](const Net::Discovered& d) {
                                         return d.port == entry.port && d.name == entry.name;
                                     });
        if (!dup) found.push_back(std::move(entry));
    }
    return found;
}

} // namespace

std::vector<Net::Discovered> Net::discover(int timeout_ms) {
    const int port = impl_->opts.discovery_port > 0 ? impl_->opts.discovery_port : 45454;
    return discover_scan(port, timeout_ms, nullptr);
}

bool Net::discover_async(int timeout_ms) {
    if (!impl_) return false;
    if (impl_->disc_running.exchange(true)) return false;  // 已有在途
    if (impl_->disc_thread.joinable()) impl_->disc_thread.join();
    impl_->disc_stop.store(false);
    const int port = impl_->opts.discovery_port > 0 ? impl_->opts.discovery_port : 45454;
    const int timeout = std::max(0, timeout_ms);
    auto scan = [this, port, timeout] {
        std::vector<Discovered> found = discover_scan(port, timeout, &impl_->disc_stop);
        {
            std::lock_guard<std::mutex> lock(impl_->disc_mtx);
            impl_->disc_result = std::move(found);
            impl_->disc_ready = true;
        }
        impl_->disc_running.store(false);
    };
    std::string error;
    if (launch(impl_->disc_thread, std::move(scan), error)) return true;
    impl_->disc_running.store(false);
    impl_->set_error(error);
    return false;
}

std::optional<std::vector<Net::Discovered>> Net::poll_discovered() {
    if (!impl_) return std::nullopt;
    std::lock_guard<std::mutex> lock(impl_->disc_mtx);
    if (!impl_->disc_ready) return std::nullopt;
    impl_->disc_ready = false;
    std::vector<Discovered> out = std::move(impl_->disc_result);
    impl_->disc_result.clear();
    return out;
}

bool Net::discovering() const { return impl_ && impl_->disc_running.load(); }

void Net::set_room_name(const std::string& name) {
    if (!impl_) return;
    std::lock_guard<std::mutex> lock(impl_->room_mtx);
    impl_->room_name = name;
}

void Net::set_room_open(bool open) {
    if (!impl_) return;
    std::lock_guard<std::mutex> lock(impl_->room_mtx);
    impl_->room_open = open;
}

} // namespace phos
