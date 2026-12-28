#include "api/host_modules.hpp"

#include "api/host_api.hpp"
#include "core/world_fx.hpp"

#include "api/raster_options.hpp"

namespace phos {
namespace {

Pixel ink(Color color, const sol::optional<sol::table>& opts) {
    return Pixel::from(color, api::alpha(opts ? opts->get_or("opacity", 1.) : 1.));
}

int emit(Particles& pool, int x, int y, int count, Color color, sol::optional<sol::table> opts) {
    Burst b;
    b.color = ink(color, opts);
    if (opts) {
        b.angle = opts->get_or("angle", b.angle);
        b.spread = opts->get_or("spread", b.spread);
        b.speed = opts->get_or("speed", b.speed);
        b.gravity = opts->get_or("gravity", b.gravity);
        b.life = opts->get_or("life", b.life);
        b.radius = opts->get_or("radius", b.radius);
        b.trail = opts->get_or("trail", b.trail);
    }
    return pool.emit(x, y, count, b);
}

void draw_light(Light& light, api::Canvas& dst, int x, int y, Color color, sol::optional<sol::table> opts) {
    LightStyle style;
    if (opts) {
        style.angle = opts->get_or("angle", 0.);
        style.arc = opts->get_or("arc", 0.);
        style.view_x = opts->get_or("view_x", 0);
        style.view_y = opts->get_or("view_y", 0);
    }
    const Pixel c = ink(color, opts);
    light.draw(dst.get(), x, y, c, style);
}

} // namespace

void register_effects_api(sol::state& lua, HostContext& host) {
    sol::table gfx = lua["phos"]["gfx"];
    lua.new_usertype<Light>("phos.Light", sol::no_constructor, "draw", &draw_light);
    gfx["light"] = [](const std::shared_ptr<geometry::Grid>& grid, int tile, int radius) {
        return Light(grid, tile, radius);
    };
    lua.new_usertype<Particles>("phos.Particles", sol::no_constructor,
        "count", sol::readonly_property(&Particles::count),
        "clear", &Particles::clear, "emit", &emit, "update", &Particles::update,
        "draw", [](const Particles& p, api::Canvas& dst, sol::optional<int> x, sol::optional<int> y) {
            p.draw(dst.get(), x.value_or(0), y.value_or(0));
        });
    gfx["particles"] = [&host](int capacity, sol::optional<uint32_t> seed) {
        return Particles(capacity, seed ? *seed : host.rng());
    };
}

} // namespace phos
