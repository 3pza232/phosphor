#pragma once

#include <memory>

namespace phos {

struct HostContext;
class Cartridge;

/// 一个宿主同一时间只拥有一段脚本。先关虚拟机，再回收终结回调可能触碰的宿主状态。
class HostCartBinding {
public:
    enum class Kind { game, boot };
    explicit HostCartBinding(HostContext& host, Kind kind = Kind::game);
    ~HostCartBinding();
    HostCartBinding(const HostCartBinding&) = delete;
    HostCartBinding& operator=(const HostCartBinding&) = delete;

    Cartridge* cart() const { return kind_ == Kind::game ? script_.get() : nullptr; }
    Cartridge* boot() const { return kind_ == Kind::boot ? script_.get() : nullptr; }

private:
    void reset_game_state();

    HostContext& host_;
    Kind kind_;
    std::unique_ptr<Cartridge> script_;
};

} // namespace phos
