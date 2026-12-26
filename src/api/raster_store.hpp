#pragma once

#include "core/raster.hpp"

#include <memory>
#include <string>
#include <unordered_map>

namespace sol { class state; }

namespace phos {

struct HostContext;

namespace api {

// 每个 Lua 状态独占一个仓库。缓存只弱引用只读图集，不能把调用者可写的画布共享出去。
class RasterStore {
public:
    static constexpr size_t limit = 8 * Raster::kMaxWidth * Raster::kMaxHeight;
    std::shared_ptr<Raster> create(int w, int h);
    std::shared_ptr<Raster> decode(HostContext& host, const std::string& path);
    std::shared_ptr<const Raster> sheet(HostContext& host, const std::string& path);
    size_t pixels() const { return *used_; }
    size_t hits() const { return hits_; }
    size_t cached();

private:
    std::shared_ptr<size_t> used_ = std::make_shared<size_t>(0);
    std::unordered_map<std::string, std::weak_ptr<const Raster>> cache_;
    size_t hits_ = 0;
};

} // namespace api

void register_sprite_api(sol::state& lua, HostContext& host,
                         const std::shared_ptr<api::RasterStore>& resources);

} // namespace phos
