#include "core/projection.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <stdexcept>

namespace phos {
namespace {

double dot(Vec3 a, Vec3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }

Vec3 cross(Vec3 a, Vec3 b) {
    return {a.y*b.z - a.z*b.y, a.z*b.x - a.x*b.z, a.x*b.y - a.y*b.x};
}

Vec3 unit(Vec3 a) {
    double length = std::sqrt(dot(a, a));
    if (!(length > 1e-10 && std::isfinite(length)))
        throw std::invalid_argument("expected nonzero direction");
    return a * (1 / length);
}

void check(Vec3 v) {
    if (!(std::abs(v.x) <= 1e6 && std::abs(v.y) <= 1e6 && std::abs(v.z) <= 1e6))
        throw std::invalid_argument("3D component outside +/-1000000");
}

struct Plane {
    Vec3 normal;
    double offset;
    double distance(Vec3 p) const { return dot(normal, p) + offset; }
};

// 凸三角形每裁一个半空间最多增加一个顶点。先裁剪，再做透视除法。
using Polygon = std::array<MeshPoint, 9>;

int clip(const Polygon& in, int n, Plane plane, Polygon& out) {
    int size = 0;
    auto append = [&](MeshPoint vertex) {
        if (size == int(out.size())) throw std::invalid_argument("unstable polygon clipping");
        out[size++] = vertex;
    };
    auto prev = in[n - 1];
    double d = plane.distance(prev.p);
    for (int i = 0; i < n; ++i) {
        auto cur = in[i];
        double e = plane.distance(cur.p);
        if ((d < 0 && e > 0) || (d > 0 && e < 0)) {
            const double t = d / (d - e);
            append({prev.p + (cur.p - prev.p) * t,
                           prev.u + (cur.u - prev.u) * t, prev.v + (cur.v - prev.v) * t});
        }
        if (e >= 0) append(cur);
        prev = cur;
        d = e;
    }
    return size;
}

} // namespace

void Mesh::triangle(MeshPoint a, MeshPoint b, MeshPoint c, Color tint) {
    for (const auto& v : {a, b, c}) {
        check(v.p);
        check({v.u, v.v, 0});
    }
    faces_.push_back({a, b, c, tint, false});
}

void Mesh::box(Vec3 center, Vec3 size, Color front, Color side, Color top) {
    check(center);
    check(size);
    if (size.x <= 0 || size.y <= 0 || size.z <= 0)
        throw std::invalid_argument("expected positive box dimensions");
    auto quad = [&](Vec3 origin, Vec3 width, Vec3 down, Color ink) {
        const MeshPoint a{origin,0,0}, b{origin+width,1,0};
        const MeshPoint c{origin+width+down,1,1}, d{origin+down,0,1};
        faces_.push_back({a,b,c,ink,true});
        faces_.push_back({a,c,d,ink,true});
    };
    Vec3 x{size.x,0,0}, y{0,-size.y,0}, z{0,0,size.z};
    const Vec3 p = center - (x + y + z) * .5;
    quad(p, x, y, front);
    quad(p+x+z, x*(-1), y, front);
    quad(p+x, z, y, side);
    quad(p+z, z*(-1), y, side);
    quad(p+z, x, z*(-1), top);
    quad(p+y, x, z, top);
}

Camera3::Camera3(int w, int h, double fov, double near_z, double far_z)
    : width_(w), height_(h), near_(near_z), far_(far_z) {
    if (w < 1 || w > Raster::kMaxWidth || h < 1 || h > Raster::kMaxHeight ||
        !(fov >= .01 && fov <= 3.13 && near_ >= .001 && near_ < far_ && far_ <= 1e6))
        throw std::invalid_argument("invalid viewport, vertical FOV or clipping distances");
    focal_ = h * .5 / std::tan(fov * .5);
}

void Camera3::look_at(Vec3 eye, Vec3 target) {
    check(eye);
    check(target);
    const auto forward = unit(target - eye);
    auto right = cross({0,1,0}, forward);
    right_ = dot(right, right) < 1e-18 ? unit(cross({0,0,forward.y > 0 ? -1. : 1.}, forward))
                                      : unit(right);
    up_ = cross(forward, right_);
    forward_ = forward;
    eye_ = eye;
}

void Camera3::fog(Color color, double start, double end) {
    if (!(start >= 0 && end - start >= .001 && std::isfinite(end)))
        throw std::invalid_argument("fog expects nonnegative start and greater end");
    fog_ = {color, start, 1 / (end - start)};
}

Vec3 Camera3::view(Vec3 p) const {
    return {dot(p, right_), dot(p, up_), dot(p, forward_)};
}

Vertex Camera3::screen(MeshPoint v) const {
    const double k = focal_ / v.p.z;
    return {width_*.5 + v.p.x*k, height_*.5 - v.p.y*k, v.p.z, v.u, v.v};
}

Vertex Camera3::project(Vec3 world) const {
    check(world);
    const Vec3 p = view(world - eye_);
    if (p.z < near_ || p.z > far_) return {0, 0, p.z};
    return screen({p});
}

bool Camera3::visible(Vertex v) const {
    return v.depth >= near_ && v.depth <= far_ &&
           v.x >= 0 && v.x < width_ && v.y >= 0 && v.y < height_;
}

Vec3 Camera3::unproject(double x, double y, double depth) const {
    if (!(std::isfinite(x) && std::isfinite(y) && std::isfinite(depth) && depth > 0))
        throw std::invalid_argument("unproject expects screen coordinates and positive depth");
    const Vec3 offset = right_*(x - width_*.5) + up_*(height_*.5 - y);
    return eye_ + forward_*depth + offset*(depth / focal_);
}

Vec3 Camera3::ray(double x, double y) const {
    return unit(forward_*focal_ + right_*(x - width_*.5) + up_*(height_*.5 - y));
}

void Camera3::draw(Raster& dst, const Mesh& mesh, const Pose3& pose, const Raster* texture) const {
    if (dst.width() != width_ || dst.height() != height_ || texture == &dst)
        throw std::invalid_argument("camera needs a matching viewport and separate texture");
    check(pose.position);
    check({pose.yaw, pose.pitch, pose.roll});
    check(pose.scale);
    if (pose.scale.x <= 0 || pose.scale.y <= 0 || pose.scale.z <= 0)
        throw std::invalid_argument("expected positive mesh scale");

    // 模型到相机的仿射基向量每实例只求一次，顺序为缩放、滚转、俯仰、偏航、平移。
    const double c = std::cos(pose.yaw), s = std::sin(pose.yaw);
    const double cp = std::cos(pose.pitch), sp = std::sin(pose.pitch);
    const double cr = std::cos(pose.roll), sr = std::sin(pose.roll);
    const Vec3 x{c,0,-s}, y{s*sp,cp,c*sp}, z{s*cp,-sp,c*cp};
    const Vec3 dx = view(x*cr + y*sr) * pose.scale.x;
    const Vec3 dy = view(y*cr - x*sr) * pose.scale.y;
    const Vec3 dz = view(z) * pose.scale.z;
    const Vec3 origin = view(pose.position - eye_);
    auto transform = [&](MeshPoint v) {
        v.p = origin + dx*v.p.x + dy*v.p.y + dz*v.p.z;
        return v;
    };
    const double h = height_*.5 / focal_, w = width_*.5 / focal_;
    const Plane planes[] = {{{0,0,1}, -near_}, {{0,0,-1}, far_},
                            {{1,0,w},0}, {{-1,0,w},0}, {{0,1,h},0}, {{0,-1,h},0}};
    Polygon first, second;
    for (const auto& face : mesh.faces()) {
        auto a = transform(face.a), b = transform(face.b), c0 = transform(face.c);
        if (face.cull && dot(cross(b.p-a.p, c0.p-a.p), a.p) >= 0) continue;
        first[0] = a;
        first[1] = b;
        first[2] = c0;
        auto* in = &first;
        auto* out = &second;
        int n = 3;
        for (auto plane : planes) {
            if (plane.distance(a.p) >= 0 && plane.distance(b.p) >= 0 &&
                plane.distance(c0.p) >= 0) continue;
            n = clip(*in, n, plane, *out);
            if (n < 3) break;
            std::swap(in, out);
        }
        if (n < 3) continue;
        const auto root = screen((*in)[0]);
        auto prev = screen((*in)[1]);
        for (int i = 2; i < n; ++i) {
            auto next = screen((*in)[i]);
            dst.triangle(root, prev, next, face.tint, texture, fog_);
            prev = next;
        }
    }
}

} // namespace phos
