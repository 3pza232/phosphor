#pragma once

#include "core/raster.hpp"

namespace phos {

struct Vec3 {
    double x, y, z;
    Vec3 operator+(Vec3 b) const { return {x + b.x, y + b.y, z + b.z}; }
    Vec3 operator-(Vec3 b) const { return {x - b.x, y - b.y, z - b.z}; }
    Vec3 operator*(double k) const { return {x * k, y * k, z * k}; }
};

struct MeshPoint {
    Vec3 p;
    double u = 0, v = 0;
};

struct Pose3 {
    Vec3 position{};
    double yaw = 0, pitch = 0, roll = 0;
    Vec3 scale{1, 1, 1};
};

// 静态局部坐标，可在同一帧多次实例化。三角形双面，封闭盒体额外做背面剔除。
class Mesh {
public:
    struct Face {
        MeshPoint a, b, c;
        Color tint;
        bool cull;
    };
    void triangle(MeshPoint a, MeshPoint b, MeshPoint c, Color tint);
    void box(Vec3 center, Vec3 size, Color front, Color side, Color top);
    const std::vector<Face>& faces() const { return faces_; }
private:
    std::vector<Face> faces_;
};

// +Y 向上，默认视线 +Z，视场角为垂直方向的弧度。
class Camera3 {
public:
    Camera3(int w, int h, double fov, double near_z, double far_z);
    void look_at(Vec3 eye, Vec3 target);
    void fog(Color color, double start, double end);
    Vertex project(Vec3 world) const;
    bool visible(Vertex point) const;
    Vec3 unproject(double x, double y, double depth) const;
    Vec3 ray(double x, double y) const;
    void draw(Raster& dst, const Mesh& mesh, const Pose3& pose = {},
              const Raster* texture = nullptr) const;
private:
    Vec3 view(Vec3 v) const;
    Vertex screen(MeshPoint v) const;
    int width_, height_;
    double focal_, near_, far_;
    Vec3 eye_{}, right_{1,0,0}, up_{0,1,0}, forward_{0,0,1};
    Fog fog_{};
};

} // namespace phos
