#include "harness.hpp"
#include "core/geometry.hpp"
#include "core/layered_screen.hpp"
#include "core/raster.hpp"
#include "core/projection.hpp"
#include "core/sample_mix.hpp"

#include <climits>
#include <cmath>
#include <stdexcept>

using namespace phos;

TEST(raster_rgba_import_matches_transparent_source_over) {
    const uint8_t rgba[] = {3, 17, 91, 0, 12, 255, 12, 1, 9, 6, 27, 128, 8, 16, 251, 255};
    Raster direct(2, 2, rgba, sizeof(rgba));
    Raster original(2, 2);
    for (int i = 0; i < 4; ++i) {
        const auto* p = rgba + 4 * i;
        original.plot(i % 2, i / 2, {p[0], p[1], p[2], p[3]});
        const Pixel a = direct.image().data[i], b = original.image().data[i];
        CHECK(a.r == b.r && a.g == b.g && a.b == b.b && a.a == b.a);
    }
    bool rejected = false;
    try { Raster bad(2, 2, rgba, sizeof(rgba) - 1); }
    catch (const std::invalid_argument&) { rejected = true; }
    CHECK(rejected);
}

TEST(raster_alpha_clipping_and_extreme_coordinates) {
    Raster r(5, 4);
    const Pixel red{255, 0, 0, 128}, blue{0, 0, 255, 128};
    r.rect(-1, -1, 3, 3, red);
    r.plot(0, 0, blue);
    auto p = r.image().at(0, 0);
    CHECK_EQ(int(p.a), 192);
    CHECK_EQ(int(p.r), 85);
    CHECK_EQ(int(p.b), 170);
    CHECK_EQ(int(r.image().at(1, 1).a), 128);
    r.rect(INT_MAX, INT_MAX, INT_MAX, INT_MAX, red);
    r.disc(INT_MIN, 0, INT_MAX, blue);
    r.line(INT_MIN, 2, INT_MAX, 2, blue);
    CHECK_EQ(int(r.image().at(4, 2).b), 255);
    CHECK_EQ(int(r.image().at(2, 3).a), 0);
    r.clear();
    r.disc(2, 1, 2, red, true);
    CHECK_EQ(int(r.image().at(2, 1).a), 128);
    CHECK_EQ(int(r.image().at(3, 1).a), 72);
    CHECK_EQ(int(r.image().at(4, 1).a), 0);
}

TEST(raster_opaque_blend_matches_general_formula) {
    // 参考公式保留未约分的 alpha 分母，覆盖全部透明度与明暗两个方向的舍入边界。
    for (unsigned alpha = 0; alpha <= 255; ++alpha) {
        for (unsigned value = 0; value <= 255; ++value) {
            Pixel dest{0, 255, uint8_t(255 - value), 255};
            dest.over({uint8_t(value), uint8_t(value), uint8_t(value), uint8_t(alpha)});
            auto reference = [&](unsigned bg) {
                return (value * alpha * 255 + bg * 255 * (255 - alpha) + 65025 / 2) / 65025;
            };
            CHECK_EQ(unsigned(dest.r), reference(0));
            CHECK_EQ(unsigned(dest.g), reference(255));
            CHECK_EQ(unsigned(dest.b), reference(255 - value));
            CHECK_EQ(int(dest.a), 255);
        }
    }
}

TEST(raster_clipped_blit_matches_individual_pixels) {
    Raster src(8, 4), actual(5, 3), expected(5, 3);
    for (int y = 0; y < 4; ++y)
        for (int x = 0; x < 8; ++x)
            src.plot(x, y, {uint8_t(x * 30), uint8_t(y * 40), 190, uint8_t(x % 3 * 127)});
    for (bool flip : {false, true}) for (int x : {-4, -1, 0, 3}) for (int opacity : {0, 1, 127, 255}) {
        actual.clear({20, 10, 80, 150});
        expected.clear({20, 10, 80, 150});
        actual.blit(src, x, -1, 1, flip, uint8_t(opacity), 1, 1, 6, 3);
        for (int j = 0; j < 3; ++j) for (int i = 0; i < 6; ++i) {
            auto p = src.image().at(1 + (flip ? 5 - i : i), 1 + j);
            p.a = uint8_t((p.a * opacity + 127) / 255);
            expected.plot(x + i, j - 1, p);
        }
        for (size_t i = 0; i < expected.image().data.size(); ++i) {
            auto a = actual.image().data[i], b = expected.image().data[i];
            CHECK(a.r == b.r && a.g == b.g && a.b == b.b && a.a == b.a);
        }
    }
}

TEST(raster_sheet_flip_scale_clipping) {
    Raster src(3, 2), dst(4, 2);
    src.plot(1, 1, {255,0,0,255});
    src.plot(2, 1, {0,255,0,255});
    dst.blit(src, -1, 0, 2, true, 128, 1, 1, 2, 1);
    CHECK_EQ(int(dst.image().at(0, 0).g), 255);
    CHECK_EQ(int(dst.image().at(1, 1).r), 255);
    CHECK_EQ(int(dst.image().at(2, 1).a), 128);
    CHECK_EQ(int(dst.image().at(3, 1).a), 0);
    bool rejected = false;
    try { dst.blit(src, 0, 0, 1, true, 255, 2, 0, 2, 1); }
    catch (const std::invalid_argument&) { rejected = true; }
    CHECK(rejected);
}

TEST(raster_depth_is_perspective_correct_and_resets) {
    Raster r(8, 8);
    const Color red{255,0,0}, blue{0,0,255};
    auto front = [&] { r.triangle({0,0,1}, {8,0,8}, {0,8,8}, red); };
    auto back = [&] { r.triangle({0,8,3}, {8,0,3}, {0,0,3}, blue); };
    front();
    back();
    CHECK_EQ(int(r.image().at(2, 1).r), 255);
    CHECK_EQ(int(r.image().at(6, 0).b), 255);
    CHECK_EQ(int(r.image().at(7, 7).a), 0);
    r.clear();
    back();
    CHECK_EQ(int(r.image().at(2, 1).b), 255);
    front();
    CHECK_EQ(int(r.image().at(2, 1).r), 255);
}

TEST(grid_rays_and_shadow) {
    geometry::Grid grid({"..#.", ".#..", "...."}, '#');
    CHECK(grid.blocked(-1, 0));
    CHECK(!grid.cast({0.5,0.5}, {0,0}));
    CHECK(!grid.cast({0.5,0.5}, {0,2}));
    auto hit = grid.cast({0.5,0.5}, {3,0});
    CHECK(hit && hit->t == .5 && hit->nx == -1 && hit->column == 2);
    hit = grid.cast({1.5,0.5}, {-1,1});
    CHECK(hit && hit->t == .5 && hit->ny == -1);
    hit = grid.cast({1.5,1.5}, {0,0});
    CHECK(hit && hit->t == 0 && hit->nx == 0 && hit->ny == 0);
    Raster r(16, 12);
    r.light(grid, 4, 1, 1, 16, {255,255,255,255});
    CHECK_EQ(int(r.image().at(1, 1).a), 255);
    CHECK_EQ(int(r.image().at(14, 1).a), 0);
    CHECK(r.image().at(1, 10).a > 0);
    CHECK_EQ(int(r.image().at(10, 10).a), 0);
}

TEST(segment_box_and_contact) {
    using namespace geometry;
    CHECK(overlap({0,0,1,1}, {1,1,1,1}));
    CHECK(circles({1,2}, 2, {4,6}, 3));
    CHECK(!circles({1,2}, 1, {4,6}, 3));
    const Box box{4,4,2,2};
    CHECK(!segment({1,4}, {0,10}, box));
    CHECK(!segment({2,4}, {1,0}, box));
    auto hit = segment({5,8}, {0,-4}, box);
    CHECK(hit && hit->t == .5 && hit->ny == 1);
    hit = segment({5,5}, {10,0}, box);
    CHECK(hit && hit->t == 0 && hit->nx == 0);
}

TEST(stereo_pan_pitch_and_loop_boundary) {
    using namespace audio_mix;
    CHECK(balance(-1).left == 1 && balance(-1).right == 0);
    CHECK(balance(.5).left == .5 && balance(.5).right == 1);
    CHECK(balance(0).left == 1 && balance(0).right == 1);
    const float samples[]{1, 0, 0, 1};
    double cursor = 0;
    Stereo frame{};
    CHECK(next(samples, 2, false, cursor, 1, frame) && frame.left == 1);
    CHECK(next(samples, 2, false, cursor, 1, frame) && frame.right == 1);
    CHECK(!next(samples, 2, false, cursor, 1, frame));
    cursor = 1.5;
    CHECK(next(samples, 2, true, cursor, .75f, frame));
    CHECK(frame.left == .5 && frame.right == .5);
    CHECK(next(samples, 2, true, cursor, 4, frame));
    CHECK(frame.left == .75 && frame.right == .25 && cursor == 4.25);
    CHECK(!next(samples, 0, true, cursor, 1, frame));
}

TEST(camera3_projection_ray_and_vertical_view) {
    Camera3 camera(80, 40, std::acos(0.), .5, 20);
    camera.look_at({1, 2, 3}, {2, 2, 3});
    const auto point = camera.project({5, 3, 1});
    CHECK(camera.visible(point));
    CHECK(std::abs(point.x - 50) < 1e-8);
    CHECK(std::abs(point.y - 15) < 1e-8);
    auto world = camera.unproject(point.x, point.y, point.depth);
    CHECK(std::abs(world.x - 5) < 1e-8);
    CHECK(std::abs(world.y - 3) < 1e-8);
    CHECK(std::abs(world.z - 1) < 1e-8);
    auto ray = camera.ray(point.x, point.y);
    CHECK(std::abs(ray.x - 4 / std::sqrt(21.)) < 1e-8);
    CHECK(std::abs(ray.y - 1 / std::sqrt(21.)) < 1e-8);
    CHECK(!camera.visible(camera.project({0,2,3})));
    CHECK(!camera.visible(camera.project({30,2,3})));
    camera.look_at({0,2,0}, {0,0,0});
    CHECK_EQ(camera.ray(40,20).y, -1.);
    bool rejected = false;
    try { camera.look_at({}, {}); }
    catch (const std::invalid_argument&) { rejected = true; }
    CHECK(rejected);
    CHECK_EQ(camera.ray(40,20).y, -1.);
}

TEST(camera3_clip_depth_fog_and_box_orientation) {
    Camera3 camera(32, 32, std::acos(0.), 1, 8);
    Raster dst(32, 32);
    Mesh tri, box;
    tri.triangle({{-20,-2,4}}, {{20,-2,4}}, {{0,2,-1}}, {255,0,0});
    camera.draw(dst, tri);
    CHECK_EQ(int(dst.image().at(16,16).r), 255);
    CHECK(!std::isfinite(dst.depth(16,0)));
    dst.clear();
    camera.draw(dst, tri, {{0,0,10}});
    CHECK(!std::isfinite(dst.depth(16,16)));
    box.box({}, {2,2,2}, {255,0,0}, {0,255,0}, {0,0,255});
    camera.fog({0,0,0}, 2, 4);
    camera.draw(dst, box, {{0,0,4},std::acos(0.)});
    CHECK_EQ(int(dst.image().at(16,16).g), 128);
    CHECK(std::abs(dst.depth(16,16) - 3) < 1e-8);
    camera.draw(dst, box, {{0,0,3}});
    CHECK_EQ(int(dst.image().at(16,16).r), 255);
    dst.clear();
    camera.look_at({0,3,0},{0,0,0});
    camera.draw(dst, box);
    CHECK_EQ(int(dst.image().at(16,16).b), 255);
}

TEST(perspective_uv_and_cutout_leave_depth_holes) {
    Raster dst(8, 8), tex(2, 1);
    tex.plot(0, 0, {240, 100, 10, 255});
    tex.plot(1, 0, {10, 10, 10, 127});
    dst.triangle({0,0,1,0,0}, {8,0,4,1,0}, {0,8,1,0,1}, {255,255,255}, &tex);
    CHECK_EQ(int(dst.image().at(5,0).r), 240);
    CHECK(std::isfinite(dst.depth(5,0)));
    CHECK(!std::isfinite(dst.depth(7,0)));
    CHECK(!std::isfinite(dst.depth(7,7)));
}
