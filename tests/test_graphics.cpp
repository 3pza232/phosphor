#include "harness.hpp"
#include "core/geometry.hpp"
#include "core/layered_screen.hpp"
#include "core/raster.hpp"
#include "core/sample_mix.hpp"

#include <climits>
#include <cmath>
#include <stdexcept>

using namespace phos;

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
