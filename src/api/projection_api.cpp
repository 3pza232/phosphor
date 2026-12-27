#include "api/host_modules.hpp"
#include "core/projection.hpp"

#include <sol/sol.hpp>

#include <memory>
#include <stdexcept>

namespace phos {
namespace {

// 限额随 Lua 状态隔离。Mesh 的分配在 Lua 堆外，GC 回收实例时归还三角形额度。
struct Model {
    std::shared_ptr<size_t> used;
    Mesh mesh;

    explicit Model(std::shared_ptr<size_t> count) : used(std::move(count)) {}
    Model(const Model&) = delete;
    ~Model() { *used -= mesh.faces().size(); }

    void check(size_t n) const {
        if (mesh.faces().size() + n > 8192 || *used + n > 65536)
            throw std::invalid_argument("mesh triangle budget exceeded");
    }
};

MeshPoint point(const sol::table& t) {
    if (t.size() != 3 && t.size() != 5)
        throw std::invalid_argument("expected three coordinates with optional UV pair");
    const int count = int(t.size());
    for (int i = 1; i <= count; ++i)
        if (!t[i].is<double>()) throw std::invalid_argument("expected {x,y,z[,u,v]}");
    return {{t.get<double>(1), t.get<double>(2), t.get<double>(3)},
            t.get_or(4, 0.), t.get_or(5, 0.)};
}

void draw(const Camera3& camera, Raster& dst, const Model& model, double x, double y, double z,
          sol::optional<sol::table> options) {
    Pose3 pose;
    pose.position = {x,y,z};
    if (!options) return camera.draw(dst, model.mesh, pose);
    auto& t = *options;
    pose.yaw = t.get_or("yaw", 0.);
    pose.pitch = t.get_or("pitch", 0.);
    pose.roll = t.get_or("roll", 0.);
    pose.scale = {t.get_or("sx", 1.), t.get_or("sy", 1.), t.get_or("sz", 1.)};
    sol::object texture = t["texture"];
    if (texture.valid() && !texture.is<Raster>())
        throw std::invalid_argument("texture must be a canvas");
    camera.draw(dst, model.mesh, pose, texture.valid() ? &texture.as<Raster&>() : nullptr);
}

} // namespace

void register_projection_api(sol::state& lua) {
    sol::table gfx = lua["phos"]["gfx"];
    auto budget = std::make_shared<size_t>(0);
    gfx["mesh"] = [budget]() { return std::make_shared<Model>(budget); };
    auto mesh = lua.new_usertype<Model>("phos.Mesh", sol::no_constructor);
    mesh["triangle"] = [](Model& m, sol::table a, sol::table b, sol::table c, Color tint) {
        m.check(1);
        m.mesh.triangle(point(a), point(b), point(c), tint);
        ++*m.used;
    };
    mesh["box"] = [](Model& m, double x, double y, double z, double w, double h, double d,
                     Color front, sol::optional<Color> side, sol::optional<Color> top) {
        m.check(12);
        m.mesh.box({x,y,z}, {w,h,d}, front, side.value_or(front), top.value_or(front));
        *m.used += 12;
    };
    gfx["camera3d"] = [](int w, int h, double fov, double near_z, double far_z) {
        return Camera3(w, h, fov, near_z, far_z);
    };
    auto camera = lua.new_usertype<Camera3>("phos.Camera3D", sol::no_constructor);
    camera["look_at"] = [](Camera3& c, double x, double y, double z, double u, double v, double w) {
        c.look_at({x,y,z}, {u,v,w});
    };
    camera["fog"] = &Camera3::fog;
    camera["project"] = [](const Camera3& c, double x, double y, double z) {
        auto p = c.project({x,y,z});
        return std::make_tuple(p.x, p.y, p.depth, c.visible(p));
    };
    camera["unproject"] = [](const Camera3& c, double x, double y, double depth) {
        auto p = c.unproject(x,y,depth);
        return std::make_tuple(p.x, p.y, p.z);
    };
    camera["ray"] = [](const Camera3& c, double x, double y) {
        auto v = c.ray(x,y);
        return std::make_tuple(v.x, v.y, v.z);
    };
    camera["draw"] = &draw;
}

} // namespace phos
