#include "api/host_modules.hpp"
#include "core/physics.hpp"

#include <sol/sol.hpp>

namespace phos {

void register_physics_api(sol::state& lua) {
    using physics::World;
    lua.new_usertype<World>("phos.World", sol::no_constructor,
        "add", [](World& w, sol::table t) {
            return w.add({t.get_or("x",0.), t.get_or("y",0.), t.get<double>("w"), t.get<double>("h"),
                          t.get_or("angle",0.), t.get_or("vx",0.), t.get_or("vy",0.),
                          t.get_or("mass",1.), t.get_or("bounce",0.)});
        },
        "remove", &World::remove,
        "impulse", &World::impulse,
        "rotate", &World::rotate,
        "body", [](const World& w, int id, sol::this_state s) {
            const auto b = w.body(id);
            return sol::state_view(s).create_table_with("x",b.x, "y",b.y, "w",b.w, "h",b.h,
                "angle",b.angle, "vx",b.vx, "vy",b.vy, "mass",b.mass, "bounce",b.bounce);
        },
        "step", [](World& w, double dt, sol::this_state s) {
            sol::state_view state(s);
            auto out = state.create_table();
            for (const auto& c : w.step(dt)) {
                out.add(state.create_table_with("a",c.a,"b",c.b,"nx",c.nx,"ny",c.ny,"t",c.t));
            }
            return std::make_pair(out,w.remaining());
        });
    sol::table collision = lua["phos"]["collision"];
    collision["world"] = [](sol::optional<sol::table> options) {
        if (!options) return World();
        return World(options->get_or("gravity",0.), options->get_or("cell",32.));
    };
}

} // namespace phos
