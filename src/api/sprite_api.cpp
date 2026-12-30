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

using Sheet = api::Handle<Atlas>;
using Map = api::Handle<Tilemap>;

void draw_sprite(Sheet atlas, api::Canvas dst, int frame, double x, double y,
                 sol::optional<sol::table> options) {
    auto pose = api::pose(options, atlas.get().width(), atlas.get().height());
    atlas.get().draw(dst.get(), frame, x, y, pose);
}

} // namespace

void register_sprite_api(sol::state& lua, HostContext& host,
                         const std::shared_ptr<api::RasterStore>& resources) {
    sol::table gfx = lua["phos"]["gfx"];
    lua.new_usertype<Sheet>("phos.Atlas", sol::no_constructor,
        "width", sol::readonly_property([](const Sheet& a) { return a.get().width(); }),
        "height", sol::readonly_property([](const Sheet& a) { return a.get().height(); }),
        "count", sol::readonly_property([](const Sheet& a) { return a.get().count(); }),
        "release", &Sheet::release, "draw", &draw_sprite);
    gfx["atlas"] = [resources, &host](sol::object src, int w, int h) {
        auto image = src.get_type() == sol::type::string
            ? resources->sheet(host, src.as<std::string>()) : api::source(src);
        return Sheet{std::make_shared<Atlas>(std::move(image), w, h)};
    };
    gfx["resources"] = [resources, &host](sol::this_state state) {
        auto result = sol::state_view(state).create_table();
        result["pixels"] = resources->pixels();
        result["limit"] = api::RasterStore::limit;
        result["cached"] = resources->cached();
        result["hits"] = resources->hits();
        result["misses"] = resources->misses;
        result["decodes"] = resources->decodes;
        result["peak_pixels"] = resources->peak;
        result["pending_pixels"] = resources->pending_pixels.load();
        result["peak_pending_pixels"] = resources->peak_pending_pixels.load();
        result["collections"] = resources->collections;
        result["failures"] = resources->failures;
        result["color_bytes"] = resources->pixels() * sizeof(Pixel);
        result["depth_bytes"] = resources->depth_bytes();
        size_t snapshots = 0;
        for (const auto* layer : host.layers.draw_order())
            snapshots += layer->pixels.data.capacity() * sizeof(Pixel);
        result["snapshot_bytes"] = snapshots;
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

    lua.new_usertype<Map>("phos.Tilemap", sol::no_constructor,
        "width", sol::readonly_property([](const Map& m) { return m.get().width(); }),
        "height", sol::readonly_property([](const Map& m) { return m.get().height(); }),
        "get", [](const Map& m, int x, int y) { return m.get().get(x,y); },
        "set", [](Map& m, int x, int y, int f) { m.get().set(x,y,f); },
        "release", &Map::release,
        "draw", [](const Map& map, api::Canvas& dst, sol::optional<int> x, sol::optional<int> y) {
            return map.get().draw(dst.get(), x.value_or(0), y.value_or(0));
        },
        "collision", [](Map map, sol::table ids) {
            const size_t count = ids.size();
            if (count > 4096) throw std::invalid_argument("too many solid frames");
            std::vector<int> frames;
            for (size_t i = 1; i <= count; ++i) frames.push_back(ids.get<int>(i));
            return map.get().collision(frames);
        });
    gfx["tilemap"] = [](Sheet a, sol::table rows, sol::table legend) {
        return Map{std::make_shared<Tilemap>(make_map(a.get(), rows, legend))};
    };
    lua.new_usertype<Animation>("phos.Animation", sol::no_constructor,
        "frame", sol::readonly_property(&Animation::frame),
        "finished", sol::readonly_property(&Animation::finished),
        "paused", &Animation::paused, "reset", &Animation::reset,
        "update", [](Animation& anim, double dt) { return sol::as_table(anim.update(dt)); });
    lua.new_usertype<Animator>("phos.Animator", sol::no_constructor,
        "state", sol::readonly_property(&Animator::state),
        "frame", sol::readonly_property(&Animator::frame),
        "finished", sol::readonly_property(&Animator::finished),
        "blend", sol::readonly_property(&Animator::blend),
        "paused", &Animator::paused,
        "play", [](Animator& a, const std::string& state, sol::optional<double> time,
                   sol::optional<std::string> curve, sol::optional<bool> restart) {
            return a.play(state, time.value_or(0), easing(curve.value_or("linear")), restart.value_or(false));
        },
        "update", [](Animator& a, double dt) { return sol::as_table(a.update(dt)); },
        "draw", [](const Animator& a, Sheet sheet, api::Canvas dst, double x, double y,
                   sol::optional<sol::table> options) {
            a.draw(sheet.get(), dst.get(), x, y, api::pose(options, sheet.get().width(), sheet.get().height()));
        });
    gfx["animator"] = [](sol::table clips, const std::string& initial) {
        Animator::States states;
        for (const auto& item : clips) {
            auto name = item.first.as<std::string>();
            if (name.empty() || name.size() > 64 || states.size() >= 64)
                throw std::invalid_argument("expected 1..64 named animation clips");
            states.emplace(name, item.second.as<const Animation&>());
        }
        return Animator(std::move(states), initial);
    };
    gfx["animation"] = &make_animation;
}

} // namespace phos
