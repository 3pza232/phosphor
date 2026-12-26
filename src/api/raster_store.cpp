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
        throw std::invalid_argument("canvas dimensions must be within 1..640 x 1..360");
    const auto count = static_cast<size_t>(w) * h;
    if (*used_ + count > limit) throw std::runtime_error("canvas pixel budget exceeded");
    auto* raster = new Raster(w, h);
    *used_ += count;
    return std::shared_ptr<Raster>(raster, [used = used_, count](Raster* p) {
        delete p;
        *used -= count;
    });
}

std::shared_ptr<Raster> RasterStore::decode(HostContext& host, const std::string& path) {
    if (!host.cart_files) return {};
    const auto data = host.cart_files->read(path);
    constexpr unsigned char signature[] = {137, 80, 78, 71, 13, 10, 26, 10};
    if (!data || data->size() < sizeof(signature)) return {};
    const auto* bytes = reinterpret_cast<const stbi_uc*>(data->data());
    if (!std::equal(std::begin(signature), std::end(signature), bytes)) return {};
    int w, h;
    const int size = static_cast<int>(data->size());
    if (!stbi_info_from_memory(bytes, size, &w, &h, nullptr) ||
        w <= 0 || h <= 0 || w > Raster::kMaxWidth || h > Raster::kMaxHeight) return {};
    auto dst = create(w, h);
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
    const auto found = cache_.find(path);
    if (found != cache_.end()) {
        if (auto source = found->second.lock()) {
            ++hits_;
            return source;
        }
    }
    auto source = decode(host, path);
    if (!source) throw std::invalid_argument("atlas: cannot load PNG " + path);
    // 限制历史路径键数量。满时仍可加载未缓存的资源。
    constexpr size_t max_paths = 128;
    if (cache_.size() < max_paths || cached() < max_paths) cache_[path] = source;
    return source;
}

} // namespace phos::api
