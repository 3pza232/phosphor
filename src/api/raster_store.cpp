#include "api/raster_store.hpp"

#include "api/host_api.hpp"
#include "cart/cart_files.hpp"

#include <stb_image.h>

#include <algorithm>
#include <iterator>
#include <stdexcept>

namespace phos::api {

std::shared_ptr<Raster> RasterStore::create(int w, int h) {
    if (w <= 0 || h <= 0 || w > Raster::kMaxWidth || h > Raster::kMaxHeight)
        throw std::invalid_argument("canvas dimensions must be within 1..960 x 1..540");
    reserve(static_cast<size_t>(w) * h);
    return track(std::make_unique<Raster>(w, h));
}

void RasterStore::reserve(size_t count) {
    if (*used_ + count > limit && collect) {
        ++collections;
        collect();  // Lua GC 不统计 C++ 像素，只有触及配额时才主动回收一次。
    }
    if (*used_ + count > limit) {
        ++failures;
        throw std::runtime_error("canvas pixel budget exceeded: used " + std::to_string(*used_) +
                                 ", request " + std::to_string(count) + ", limit " + std::to_string(limit));
    }
}

std::shared_ptr<Raster> RasterStore::track(std::unique_ptr<Raster> raster) {
    const size_t count = raster->image().data.size();
    if (live_.size() >= next_sweep_) {
        depth_bytes();
        next_sweep_ = live_.size() * 2 + 64;
    }
    *used_ += count;
    peak = std::max(peak, *used_);
    auto result = std::shared_ptr<Raster>(raster.release(), [used = used_, count](Raster* p) {
        delete p;
        *used -= count;
    });
    live_.push_back(result);
    return result;
}

size_t RasterStore::depth_bytes() {
    size_t bytes = 0;
    live_.erase(std::remove_if(live_.begin(), live_.end(), [&](const auto& ref) {
        auto r = ref.lock();
        if (!r) return true;
        bytes += r->depth_bytes();
        return false;
    }), live_.end());
    return bytes;
}

std::shared_ptr<Raster> RasterStore::decode(HostContext& host, const std::string& path) {
    if (!host.cart_files) return {};
    auto decoded = read_png(*host.cart_files, path);
    if (!decoded) return {};
    reserve(decoded->image().data.size());
    ++decodes;
    return track(std::move(decoded));
}

std::unique_ptr<Raster> RasterStore::read_png(const CartFiles& files, const std::string& path, size_t remaining) {
    const auto data = files.read(path);
    constexpr unsigned char signature[] = {137, 80, 78, 71, 13, 10, 26, 10};
    if (!data || data->size() < sizeof(signature)) return {};
    const auto* bytes = reinterpret_cast<const stbi_uc*>(data->data());
    if (!std::equal(std::begin(signature), std::end(signature), bytes)) return {};
    int w, h;
    const int size = static_cast<int>(data->size());
    if (!stbi_info_from_memory(bytes, size, &w, &h, nullptr) ||
        w <= 0 || h <= 0 || w > Raster::kMaxWidth || h > Raster::kMaxHeight) return {};
    // 先检查 PNG 头，最后一张超额的贴图不再分配光栅或解码缓冲。
    if (static_cast<size_t>(w) * h > remaining)
        throw std::runtime_error("group exceeds pixel budget: " + path);
    auto dst = std::make_unique<Raster>(w, h);
    std::unique_ptr<stbi_uc, decltype(&stbi_image_free)> raw(
        stbi_load_from_memory(bytes, size, &w, &h, nullptr, STBI_rgb_alpha), stbi_image_free);
    if (!raw || w != dst->width() || h != dst->height()) return {};
    const auto* p = raw.get();
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x, p += 4) dst->plot(x, y, {p[0], p[1], p[2], p[3]});
    return dst;
}

size_t RasterStore::cached() {
    for (auto it = cache_.begin(); it != cache_.end();) {
        if (it->second.expired()) it = cache_.erase(it);
        else ++it;
    }
    return cache_.size();
}

std::shared_ptr<const Raster> RasterStore::sheet(HostContext& host, const std::string& path) {
    if (auto old = lookup(path)) return old;
    auto source = decode(host, path);
    if (!source) throw std::invalid_argument("cannot load PNG " + path);
    remember(path, source);
    return source;
}

std::shared_ptr<const Raster> RasterStore::lookup(const std::string& path) {
    if (path.size() > 1024) throw std::invalid_argument("image path too long");
    const auto found = cache_.find(path);
    if (found != cache_.end()) {
        if (auto source = found->second.lock()) {
            ++hits_;
            return source;
        }
    }
    ++misses;
    return {};
}

std::shared_ptr<const Raster> RasterStore::publish(const std::string& path,
                                                  std::unique_ptr<Raster> decoded) {
    ++decodes;
    // 异步解码期间脚本也可能同步打开同一张图。
    auto it = cache_.find(path);
    if (it != cache_.end())
        if (auto source = it->second.lock()) return source;
    reserve(decoded->image().data.size());
    auto source = track(std::move(decoded));
    remember(path, source);
    return source;
}

void RasterStore::remember(const std::string& path, const std::shared_ptr<const Raster>& source) {
    // 不淘汰仍存活的共享源。分批清理过期路径，避免对每次加载全表扫描。
    if (cache_.size() >= next_cache_sweep_) {
        cached();
        next_cache_sweep_ = cache_.size() * 2 + 64;
    }
    cache_[path] = source;
}

} // namespace phos::api
