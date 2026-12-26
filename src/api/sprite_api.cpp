#include "api/raster_store.hpp"

#include "api/host_api.hpp"
#include "core/sprites.hpp"

#include "api/raster_options.hpp"

#include <array>
#include <stdexcept>

namespace phos {
namespace {

Tilemap make_map(const Atlas& atlas, sol::table rows, sol::table legend) {
    std::array<int, 128> ids;
    ids.fill(-1);
    for (const auto& entry : legend) {
        if (entry.first.get_type() != sol::type::string || !entry.second.is<int>())
            throw std::invalid_argument("tilemap expects a character to frame table");
        const auto key = entry.first.as<std::string>();
        const int frame = entry.second.as<int>();
        if (key.size() != 1 || static_cast<unsigned char>(key[0]) >= ids.size() ||
            frame < 0 || frame > atlas.count())
            throw std::invalid_argument("invalid ASCII tile or atlas frame");
        ids[static_cast<unsigned char>(key[0])] = frame;
    }
    const size_t height = rows.size();
    if (!height || height > 512) throw std::invalid_argument("tilemap expects 1..512 rows");
    auto read_row = [&](size_t i) {
        auto row = rows.get<sol::object>(i);
        if (row.get_type() != sol::type::string)
            throw std::invalid_argument("expected ASCII tilemap row");
        return row.as<std::string>();
    };
    const auto width = read_row(1).size();
    if (!width || width > 512) throw std::invalid_argument("tilemap expects 1..512 columns");
    Tilemap map(atlas, int(width), int(height));
    for (size_t y = 0; y < height; ++y) {
        const auto row = read_row(y + 1);
        if (row.size() != width) throw std::invalid_argument("unequal tilemap rows");
        for (size_t x = 0; x < width; ++x) {
            const unsigned char code = row[x];
            if (code >= ids.size() || ids[code] < 0)
                throw std::invalid_argument("unmapped tile at (" + std::to_string(x) + "," +
                                            std::to_string(y) + ")");
            map.set(int(x), int(y), ids[code]);
        }
    }
    return map;
}

Animation make_animation(sol::table keys, sol::optional<bool> loop) {
    const size_t count = keys.size();
    if (!count || count > 512) throw std::invalid_argument("animation expects 1..512 keys");
    std::vector<Keyframe> frames;
    frames.reserve(count);
    for (size_t i = 1; i <= count; ++i) {
        auto item = keys.get<sol::object>(i);
        if (!item.is<sol::table>()) throw std::invalid_argument("expected keyframe table");
        auto key = item.as<sol::table>();
        if (!key["frame"].is<int>() || !key["time"].is<double>())
            throw std::invalid_argument("expected keyframe frame and time");
        frames.push_back({key.get<int>("frame"), key.get<double>("time"),
                          key.get_or("event", std::string{})});
    }
    return Animation(std::move(frames), loop.value_or(true));
}

void draw_sprite(const Atlas& atlas, Raster& dst, int frame, int x, int y,
                 sol::optional<sol::table> options) {
    SpritePose pose;
    if (options) {
        pose.scale = options->get_or("scale", 1);
        pose.flip = options->get_or("flip", false);
        pose.anchor_x = options->get_or("anchor_x", 0);
        pose.anchor_y = options->get_or("anchor_y", 0);
        pose.opacity = api::alpha(options->get_or("opacity", 1.));
    }
    atlas.draw(dst, frame, x, y, pose);
}

} // namespace

void register_sprite_api(sol::state& lua, HostContext& host,
                         const std::shared_ptr<api::RasterStore>& resources) {
    sol::table gfx = lua["phos"]["gfx"];
    lua.new_usertype<Atlas>("phos.Atlas", sol::no_constructor,
        "width", sol::readonly_property(&Atlas::width),
        "height", sol::readonly_property(&Atlas::height),
        "count", sol::readonly_property(&Atlas::count),
        "draw", &draw_sprite);
    gfx["atlas"] = [resources, &host](sol::object src, int w, int h) {
        if (src.get_type() == sol::type::string)
            return Atlas(resources->sheet(host, src.as<std::string>()), w, h);
        if (!src.is<Raster>()) throw std::invalid_argument("atlas expects PNG path or canvas");
        return Atlas(src.as<std::shared_ptr<Raster>>(), w, h);
    };
    gfx["resources"] = [resources](sol::this_state state) {
        auto result = sol::state_view(state).create_table();
        result["pixels"] = resources->pixels();
        result["limit"] = api::RasterStore::limit;
        result["cached"] = resources->cached();
        result["hits"] = resources->hits();
        return result;
    };
    // 仅用于比较，直接包含槽位字节。相同 id 的主题重新载入后也能识别颜色变化。
    sol::table color = lua["phos"]["color"];
    color["key"] = [&host]() {
        std::string key;
        if (host.colors()) {
            for (const Color& c : host.colors()->slots) {
                key.push_back(static_cast<char>(c.r));
                key.push_back(static_cast<char>(c.g));
                key.push_back(static_cast<char>(c.b));
            }
        }
        return key;
    };

    lua.new_usertype<Tilemap>("phos.Tilemap", sol::no_constructor,
        "width", sol::readonly_property(&Tilemap::width),
        "height", sol::readonly_property(&Tilemap::height),
        "get", &Tilemap::get, "set", &Tilemap::set,
        "draw", [](const Tilemap& map, Raster& dst, sol::optional<int> x, sol::optional<int> y) {
            return map.draw(dst, x.value_or(0), y.value_or(0));
        },
        "collision", [](const Tilemap& map, sol::table ids) {
            const size_t count = ids.size();
            if (count > 4096) throw std::invalid_argument("too many solid frames");
            std::vector<int> frames;
            for (size_t i = 1; i <= count; ++i) frames.push_back(ids.get<int>(i));
            return map.collision(frames);
        });
    gfx["tilemap"] = &make_map;
    lua.new_usertype<Animation>("phos.Animation", sol::no_constructor,
        "frame", sol::readonly_property(&Animation::frame),
        "finished", sol::readonly_property(&Animation::finished),
        "paused", &Animation::paused, "reset", &Animation::reset,
        "update", [](Animation& anim, double dt) { return sol::as_table(anim.update(dt)); });
    gfx["animation"] = &make_animation;
}

} // namespace phos
