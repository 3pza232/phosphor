#include "api/host_modules.hpp"
#include "api/host_api.hpp"
#include "api/ui_options.hpp"
#include "api/raster_store.hpp"
#include "api/raster_options.hpp"
#include "core/input.hpp"
#include "core/pixel_text.hpp"
#include "core/raster.hpp"
#include "core/geometry.hpp"
#include "core/text.hpp"

#include <sol/sol.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include <stdexcept>

namespace phos {
namespace {

using api::alpha;
using api::Canvas;
using api::Image;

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

void blit(Canvas& dst, sol::object source, double x, double y, sol::optional<sol::table> options) {
    auto src = api::source(source);
    int sx = 0, sy = 0, w = src->width(), h = src->height();
    if (options) {
        sx = options->get_or("x", 0);
        sy = options->get_or("y", 0);
        w = options->get_or("w", w);
        h = options->get_or("h", h);
    }
    const auto pose = api::pose(options, w, h);
    dst.get().sprite(*src, x, y, pose, sx, sy, w, h);
}

TextStyle text_style(sol::optional<sol::table> options, Color ink = {}) {
    TextStyle s;
    s.ink = Pixel::from(ink);
    if (!options) return s;
    auto& o = *options;
    s.size = o.get_or("size", s.size);
    s.line_height = o.get_or("line_height", 0);
    s.ink.a = alpha(o.get_or("opacity", 1.));
    const auto align = o.get_or("align", std::string("left"));
    if (align == "center") s.align = TextStyle::Align::center;
    else if (align == "right") s.align = TextStyle::Align::right;
    else if (align != "left") throw std::invalid_argument("invalid text align");
    const auto valign = o.get_or("valign", std::string("top"));
    if (valign == "middle") s.valign = TextStyle::Vertical::middle;
    else if (valign == "baseline") s.valign = TextStyle::Vertical::baseline;
    else if (valign == "bottom") s.valign = TextStyle::Vertical::bottom;
    else if (valign != "top") throw std::invalid_argument("invalid text valign");
    auto color = [&](sol::table t) {
        return Pixel::from(t.get<Color>("color"), alpha(t.get_or("opacity", 1.) * s.ink.a / 255.));
    };
    if (o["outline"].valid()) {
        auto t = o.get<sol::table>("outline");
        s.stroke = color(t);
        s.outline = t.get_or("width", 1);
    }
    if (o["shadow"].valid()) {
        auto t = o.get<sol::table>("shadow");
        s.shadow = color(t);
        s.dx = t.get_or("dx", 1);
        s.dy = t.get_or("dy", 1);
    }
    return s;
}

GlyphProvider& font(HostContext& host) {
    if (!host.pixel_font) throw std::runtime_error("pixel font unavailable");
    return host.pixel_font();
}

} // namespace

void register_graphics_api(sol::state& lua, HostContext& host) {
    auto image = lua.new_usertype<Image>("phos.Image", sol::no_constructor);
    image["width"] = sol::readonly_property([](const Image& i) { return i.get().width(); });
    image["height"] = sol::readonly_property([](const Image& i) { return i.get().height(); });
    image["release"] = &Image::release;
    auto canvas = lua.new_usertype<Canvas>("phos.Canvas", sol::no_constructor);
    canvas["width"] = sol::readonly_property([](const Canvas& c) { return c.get().width(); });
    canvas["height"] = sol::readonly_property([](const Canvas& c) { return c.get().height(); });
    canvas["release"] = &Canvas::release;
    canvas["mouse"] = [&host](const Canvas& r) {
        const auto& p = host.input->pointer;
        return std::make_tuple(p.x * r.get().width() / host.content_w,
                               p.y * r.get().height() / host.content_h, p.inside);
    };
    canvas["clear"] = [](Canvas& r, sol::optional<Color> c, sol::optional<double> opacity) {
        r.get().clear(c ? Pixel::from(*c, alpha(opacity)) : Pixel{});
    };
    canvas["get"] = [](const Canvas& r, int x, int y) {
        if (x < 0 || x >= r.get().width() || y < 0 || y >= r.get().height())
            throw std::invalid_argument("canvas:get outside bounds");
        auto p = r.get().image().at(x, y);
        return std::make_tuple(Color{p.r, p.g, p.b}, p.a / 255.);
    };
    canvas["plot"] = [](Canvas& r, int x, int y, Color c, sol::optional<double> opacity) {
        r.get().plot(x, y, Pixel::from(c, alpha(opacity)));
    };
    canvas["rect"] = [](Canvas& r, int x, int y, int w, int h, Color c, sol::optional<double> a) {
        r.get().rect(x, y, w, h, Pixel::from(c, alpha(a)));
    };
    canvas["line"] = [](Canvas& r, int x, int y, int u, int v, Color c, sol::optional<double> a) {
        r.get().line(x, y, u, v, Pixel::from(c, alpha(a)));
    };
    canvas["disc"] = [](Canvas& r, int x, int y, int radius, Color c, sol::optional<double> a) {
        r.get().disc(x, y, radius, Pixel::from(c, alpha(a)));
    };
    canvas["glow"] = [](Canvas& r, int x, int y, int radius, Color c, sol::optional<double> a) {
        r.get().disc(x, y, radius, Pixel::from(c, alpha(a)), true);
    };
    canvas["light"] = [](Canvas& r, const geometry::Grid& grid, int tile, int x, int y,
                         int radius, Color c, sol::optional<double> a) {
        r.get().light(grid, tile, x, y, radius, Pixel::from(c, alpha(a)));
    };
    canvas["triangle"] = [](Canvas& r, double x, double y, double z, double u, double v, double d,
                            double i, double j, double k, Color c) {
        r.get().triangle({x,y,z}, {u,v,d}, {i,j,k}, c);
    };
    canvas["depth"] = [](Canvas& c, int x, int y) { return c.get().depth(x,y); };
    canvas["indexed"] = [](Canvas c, const std::string& bytes, sol::table colors) {
        indexed(c.get(), bytes, colors);
    };
    canvas["sprite"] = [](Canvas c, int x, int y, sol::table rows, sol::table colors) {
        sprite(c.get(), x, y, rows, colors);
    };
    canvas["blit"] = &blit;
    canvas["present"] = [&host](const Canvas& r, const std::string& name) {
        auto* layer = host.layers.find(name);
        if (!layer) throw std::invalid_argument("canvas:present expects an existing layer");
        layer->pixels = r.get().image();
        layer->has_pixels = true;
    };

    sol::table phos = lua["phos"];
    auto gfx = phos.create_named("gfx");
    auto resources = std::make_shared<api::RasterStore>();
    resources->collect = [L = lua.lua_state()] { lua_gc(L, LUA_GCCOLLECT); };
    gfx["canvas"] = [resources](int w, int h) { return Canvas{resources->create(w, h)}; };
    gfx["png"] = [resources, &host](const std::string& path, sol::this_state state) {
        auto raster = resources->decode(host, path);
        if (!raster) return sol::make_object(state, sol::nil);
        return sol::make_object(state, Canvas{std::move(raster)});
    };
    gfx["image"] = [resources, &host](const std::string& path) {
        return Image{resources->sheet(host, path)};
    };
    canvas["text"] = [&host](Canvas& dst, int x, int y, const std::string& str, Color ink,
                              sol::optional<sol::table> options) {
        const auto style = text_style(options, ink);
        pixel_text(font(host), str, style, &dst.get(), x, y);
    };
    gfx["measure_text"] = [&host](const std::string& str, sol::optional<sol::table> options,
                                  sol::this_state state) {
        const auto m = pixel_text(font(host), str, text_style(options));
        sol::state_view lua(state);
        auto rect = [&](TextBounds b) {
            return lua.create_table_with("x", b.x, "y", b.y, "w", b.w, "h", b.h);
        };
        return lua.create_table_with("width", m.width, "height", m.height, "lines", m.lines,
            "line_height", m.line_height, "ascent", m.ascent, "descent", m.descent,
            "baseline", m.baseline, "ink_bounds", rect(m.ink_bounds), "bounds", rect(m.bounds));
    };
    register_projection_api(lua);
    register_preload_api(lua, host, resources);
    register_sprite_api(lua, host, resources);
}

} // namespace phos
