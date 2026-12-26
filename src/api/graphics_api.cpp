#include "api/host_modules.hpp"
#include "api/host_api.hpp"
#include "api/ui_options.hpp"
#include "cart/cart_files.hpp"
#include "core/raster.hpp"
#include "core/geometry.hpp"
#include "core/text.hpp"

#include <sol/sol.hpp>
#include <stb_image.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include <stdexcept>

namespace phos {
namespace {

uint8_t alpha(sol::optional<double> value) {
    const double a = value.value_or(1);
    if (!std::isfinite(a)) throw std::invalid_argument("opacity must be finite");
    return static_cast<uint8_t>(std::clamp(a, 0., 1.) * 255 + .5);
}

// 逐行按字节读取，索引 0 也是有效色号。先验证整张图，再写入目标。
void indexed(Raster& raster, const std::string& bytes, sol::table palette) {
    if (bytes.size() != raster.image().data.size())
        throw std::invalid_argument("indexed expects width * height bytes");
    std::array<Pixel, 256> colors{};
    for (const auto& entry : palette) {
        if (entry.first.get_type() != sol::type::number || !entry.second.is<Color>())
            throw std::invalid_argument("indexed expects integer keys and Color values");
        const double index = entry.first.as<double>();
        if (!(index >= 0 && index <= 255 && std::floor(index) == index))
            throw std::invalid_argument("palette index must be an integer in 0..255");
        colors[static_cast<size_t>(index)] = Pixel::from(entry.second.as<Color>());
    }
    raster.clear();
    size_t pos = 0;
    for (int y = 0; y < raster.height(); ++y)
        for (int x = 0; x < raster.width(); ++x)
            raster.plot(x, y, colors[static_cast<unsigned char>(bytes[pos++])]);
}

void sprite(Raster& raster, int x, int y, sol::table rows, sol::table palette) {
    const auto colors = api::read_sprite_colors(palette);
    const auto count = rows.size();
    if (count > Raster::kMaxHeight) throw std::invalid_argument("sprite too tall");
    for (size_t i = 0; i < count; ++i) {
        const int64_t v = int64_t(y) + static_cast<int>(i);
        if (v < 0 || v >= raster.height()) continue;
        const auto row = rows.get<std::string>(i + 1);
        if (row.size() > 4 * Raster::kMaxWidth) throw std::invalid_argument("sprite row too long");
        const auto points = text::decode(row);
        for (size_t j = 0; j < points.size(); ++j) {
            const int64_t u = int64_t(x) + static_cast<int>(j);
            if (u >= raster.width()) break;
            if (u < 0) continue;
            if (const auto* c = colors.find(points[j])) raster.plot(int(u), int(v), Pixel::from(*c));
        }
    }
}

void blit(Raster& dst, const Raster& src, int x, int y, sol::optional<sol::table> options) {
    int sx = 0, sy = 0, w = src.width(), h = src.height(), scale = 1;
    bool flip = false;
    uint8_t opacity = 255;
    if (options) {
        auto& opts = *options;
        sx = opts.get_or("x", 0);
        sy = opts.get_or("y", 0);
        w = opts.get_or("w", w);
        h = opts.get_or("h", h);
        scale = opts.get_or("scale", 1);
        flip = opts.get_or("flip", false);
        opacity = alpha(opts.get_or("opacity", 1.));
    }
    dst.blit(src, x, y, scale, flip, opacity, sx, sy, w, h);
}

} // namespace

void register_graphics_api(sol::state& lua, HostContext& host) {
    auto canvas = lua.new_usertype<Raster>("phos.Canvas", sol::no_constructor);
    canvas["width"] = sol::readonly_property(&Raster::width);
    canvas["height"] = sol::readonly_property(&Raster::height);
    canvas["clear"] = [](Raster& r, sol::optional<Color> c, sol::optional<double> opacity) {
        r.clear(c ? Pixel::from(*c, alpha(opacity)) : Pixel{});
    };
    canvas["get"] = [](const Raster& r, int x, int y) {
        if (x < 0 || x >= r.width() || y < 0 || y >= r.height())
            throw std::invalid_argument("canvas:get outside bounds");
        auto p = r.image().at(x, y);
        return std::make_tuple(Color{p.r, p.g, p.b}, p.a / 255.);
    };
    canvas["plot"] = [](Raster& r, int x, int y, Color c, sol::optional<double> opacity) {
        r.plot(x, y, Pixel::from(c, alpha(opacity)));
    };
    canvas["rect"] = [](Raster& r, int x, int y, int w, int h, Color c, sol::optional<double> a) {
        r.rect(x, y, w, h, Pixel::from(c, alpha(a)));
    };
    canvas["line"] = [](Raster& r, int x, int y, int u, int v, Color c, sol::optional<double> a) {
        r.line(x, y, u, v, Pixel::from(c, alpha(a)));
    };
    canvas["disc"] = [](Raster& r, int x, int y, int radius, Color c, sol::optional<double> a) {
        r.disc(x, y, radius, Pixel::from(c, alpha(a)));
    };
    canvas["glow"] = [](Raster& r, int x, int y, int radius, Color c, sol::optional<double> a) {
        r.disc(x, y, radius, Pixel::from(c, alpha(a)), true);
    };
    canvas["light"] = [](Raster& r, const geometry::Grid& grid, int tile, int x, int y,
                         int radius, Color c, sol::optional<double> a) {
        r.light(grid, tile, x, y, radius, Pixel::from(c, alpha(a)));
    };
    canvas["triangle"] = [](Raster& r, double x, double y, double z, double u, double v, double d,
                            double i, double j, double k, Color c) {
        r.triangle({x,y,z}, {u,v,d}, {i,j,k}, c);
    };
    canvas["indexed"] = &indexed;
    canvas["sprite"] = &sprite;
    canvas["blit"] = &blit;
    canvas["present"] = [&host](const Raster& r, const std::string& name) {
        auto* layer = host.layers.find(name);
        if (!layer) throw std::invalid_argument("canvas:present expects an existing layer");
        layer->pixels = r.image();
        layer->has_pixels = true;
    };

    sol::table phos = lua["phos"];
    auto gfx = phos.create_named("gfx");
    // 配额属于 Lua 状态，回收时无需访问已经拔出的卡带或宿主。
    auto used = std::make_shared<size_t>(0);
    auto create = [used](int w, int h) {
        constexpr size_t limit = 8 * Raster::kMaxWidth * Raster::kMaxHeight;
        if (w <= 0 || h <= 0 || w > Raster::kMaxWidth || h > Raster::kMaxHeight)
            throw std::invalid_argument("canvas dimensions must be within 1..640 x 1..360");
        const auto count = static_cast<size_t>(w) * h;
        if (*used + count > limit) throw std::runtime_error("canvas pixel budget exceeded");
        auto* raster = new Raster(w, h);
        *used += count;
        return std::shared_ptr<Raster>(raster, [used, count](Raster* p) {
            delete p;
            *used -= count;
        });
    };
    gfx["canvas"] = create;
    gfx["png"] = [&host, create](const std::string& path) -> std::shared_ptr<Raster> {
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
    };
}

} // namespace phos
