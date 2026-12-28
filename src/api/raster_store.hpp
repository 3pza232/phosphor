#pragma once

#include "core/raster.hpp"

#include <atomic>
#include <memory>
#include <functional>
#include <stdexcept>
#include <string>
#include <unordered_map>

namespace sol { class state; }

namespace phos {

struct HostContext;
class CartFiles;

namespace api {

// Lua 持有句柄，依赖项只持有底层资源。release 不影响已建的图集与地图。
template<class T>
struct Handle {
    std::shared_ptr<T> data;
    T& get() const {
        if (!data) throw std::runtime_error("graphics handle released");
        return *data;
    }
    void release() { data.reset(); }
};
using Canvas = Handle<Raster>;
using Image = Handle<const Raster>;

// 每个 Lua 状态独占一个仓库。缓存只弱引用只读图集，不能把调用者可写的画布共享出去。
class RasterStore {
public:
    static constexpr size_t limit = 8 * 640 * 360;
    std::shared_ptr<Raster> create(int w, int h);
    std::shared_ptr<Raster> decode(HostContext& host, const std::string& path);
    std::shared_ptr<const Raster> sheet(HostContext& host, const std::string& path);
    std::shared_ptr<const Raster> lookup(const std::string& path);
    std::shared_ptr<const Raster> publish(const std::string& path, std::unique_ptr<Raster> decoded);
    static std::unique_ptr<Raster> read_png(const CartFiles& files, const std::string& path,
                                            size_t remaining = limit);
    // 同时只有一组在解码。工作线程只发布计数，主线程在接收/取消后清零暂存量。
    std::atomic<size_t> pending_pixels{0}, peak_pending_pixels{0};
    size_t pixels() const { return *used_; }
    size_t hits() const { return hits_; }
    size_t cached();
    size_t peak = 0, decodes = 0, misses = 0, collections = 0, failures = 0;
    std::function<void()> collect;
    size_t depth_bytes();


private:
    void reserve(size_t count);
    std::shared_ptr<Raster> track(std::unique_ptr<Raster> raster);
    void remember(const std::string& path, const std::shared_ptr<const Raster>& source);
    std::shared_ptr<size_t> used_ = std::make_shared<size_t>(0);
    std::unordered_map<std::string, std::weak_ptr<const Raster>> cache_;
    size_t hits_ = 0, next_sweep_ = 64, next_cache_sweep_ = 64;
    std::vector<std::weak_ptr<Raster>> live_;
};

} // namespace api

void register_preload_api(sol::state&, HostContext&, const std::shared_ptr<api::RasterStore>&);
void register_sprite_api(sol::state& lua, HostContext& host,
                         const std::shared_ptr<api::RasterStore>& resources);

} // namespace phos
