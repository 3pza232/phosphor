#include "harness.hpp"

#include "core/cabinet.hpp"
#include "core/sprites.hpp"
#include "core/physics.hpp"
#include "core/world_fx.hpp"

#include <climits>
#include <cmath>
#include <limits>
#include <random>
#include <stdexcept>

using namespace phos;

TEST(cabinet_aperture_is_in_art_pixels_and_cannot_expand_without_bound) {
    RasterImage art{718, 459, {}};
    CabinetFrame frame{&art, {39, 35, 640, 360}};
    CHECK(frame.opening.fits(art));
    const auto bounds = frame.bounds(1280, 720);
    CHECK_EQ(bounds.w, 1436);
    CHECK_EQ(bounds.h, 918);
    CHECK_EQ(bounds.x, 78);
    CHECK_EQ(bounds.y, 70);
    for (auto invalid : {Aperture{-1, 4, 640, 360}, {39, 100, 640, 360}, {0, 0, 640, 359},
                          {0, 0, 16, 9}, {INT_MAX, 0, 640, 360}, {0, 0, INT_MAX, 0}})
        CHECK(!invalid.fits(art));
    const auto bare = CabinetFrame{}.bounds(1360, 765);
    CHECK_EQ(bare.w, 1360);
    CHECK_EQ(bare.h, 765);
    CHECK_EQ(bare.x, 0);
    CHECK_EQ(bare.y, 0);
}

namespace {

template<class F> bool rejects(F test) {
    try { test(); }
    catch (const std::logic_error&) { return true; }
    return false;
}

std::shared_ptr<Raster> sheet() {
    auto src = std::make_shared<Raster>(4, 4);
    src->rect(0, 0, 2, 2, {255, 0, 0, 255});
    src->rect(2, 0, 2, 2, {0, 255, 0, 255});
    src->plot(0, 2, {0, 0, 255, 255});
    return src;
}

bool same(const Raster& a, const Raster& b) {
    if (a.width() != b.width() || a.height() != b.height()) return false;
    for (int x = 0; x < a.width(); ++x) {
        for (int y = 0; y < a.height(); ++y) {
            auto u = a.image().at(x, y), v = b.image().at(x, y);
            if (u.r != v.r || u.g != v.g || u.b != v.b || u.a != v.a) return false;
        }
    }
    return true;
}

} // namespace

TEST(sprite_anchor_and_visible_tiles) {
    Atlas atlas(sheet(), 2, 2);
    Raster dst(3, 2);
    CHECK_EQ(atlas.count(), 4);
    CHECK(rejects([] { Atlas bad(sheet(), 3, 2); }));
    CHECK(rejects([&] { atlas.draw(dst, 5, 0, 0); }));
    atlas.draw(dst, 3, 2, 0, {2, true, 123, 1, 0});
    CHECK_EQ(dst.image().at(2, 1).a, 123);
    CHECK_EQ(dst.image().at(2, 1).b, 255);
    CHECK_EQ(dst.image().at(0, 1).a, 0);
    atlas.draw(dst, 2, INT_MIN, 0, {2, false, 255, 2, 0});
    CHECK_EQ(dst.image().at(2, 1).a, 123);
    Tilemap map(atlas, 512, 512);
    map.set(0, 0, 1);
    map.set(1, 0, 2);
    map.set(511, 511, 1);
    CHECK_EQ(map.draw(dst, 1, 0), 2);
    CHECK_EQ(dst.image().at(0, 1).r, 255);
    CHECK_EQ(dst.image().at(1, 1).g, 255);
    CHECK_EQ(map.draw(dst, -2, -1), 1);
    CHECK_EQ(dst.image().at(2, 1).r, 255);
    CHECK_EQ(map.draw(dst, INT_MIN, INT_MAX), 0);
    CHECK_EQ(map.draw(dst, 1023, 1023), 1);
    const auto old = map.collision({2});
    map.set(1, 0, 0);
    CHECK(old->blocked(1, 0));
    CHECK(!map.collision({2})->blocked(1, 0));
    CHECK(rejects([&] { map.set(-1, 0, 0); }));
    CHECK(rejects([&] { map.set(0, 0, -1); }));
}

TEST(sprite_transform_clips_to_frame_and_keeps_the_pivot_fixed) {
    const auto src = sheet();
    Atlas atlas(src, 2, 2);
    Raster reference(7, 6), dst(7, 6);
    for (bool flip : {false, true}) {
        SpritePose p{3, flip, 190, 1, 1};
        reference.blit(*src, -1, 1, 3, flip, 190, 0, 2, 2, 2);
        atlas.draw(dst, 3, 2, 4, p);
        CHECK(same(dst, reference));
    }
    SpritePose p;
    p.anchor_x = p.anchor_y = 1;
    p.angle = std::acos(-1.) / 4;
    p.scale = 2;
    dst.clear();
    atlas.draw(dst, 1, 3.5, 2.5, p);
    // 4×4 的正方形旋转 45°。覆盖中心和曼哈顿距离不超过 2 的像素。
    for (int y = 0; y < dst.height(); ++y) {
        for (int x = 0; x < dst.width(); ++x) {
            const auto& pixel = dst.image().at(x, y);
            CHECK_EQ(pixel.r, std::abs(x - 3) + std::abs(y - 2) <= 2 ? 255 : 0);
            CHECK_EQ(pixel.g, 0);
            CHECK_EQ(pixel.b, 0);
        }
    }
    dst.clear();
    p.angle *= 2;
    p.anchor_x = -0.5;
    p.scale = 1;
    atlas.draw(dst, 3, 1, .5, p);
    CHECK_EQ(dst.image().at(1, 1).b, 255);
    p.anchor_y = std::numeric_limits<double>::infinity();
    CHECK(rejects([&] { atlas.draw(dst, 3, 1, 1, p); }));
}

TEST(blit_fast_path_matches_reference_for_all_edges) {
    const auto src = sheet();
    src->plot(3, 3, {48, 57, 69, 128});
    for (int y = -5; y <= 4; ++y) {
        for (int x = -5; x <= 4; ++x) {
            Raster dst(3, 3), reference(3, 3);
            dst.clear({85, 21, 13, 67});
            reference.clear({85, 21, 13, 67});
            dst.blit(*src, x, y, 1, false, 255, 0, 0, 4, 4);
            for (int v = 0; v < 4; ++v)
                for (int u = 0; u < 4; ++u)
                    reference.plot(x + u, y + v, src->image().at(u, v));
            CHECK(same(dst, reference));
        }
    }
}

TEST(animation_events_across_loop_pause_and_restart) {
    Animation clip({{1, .1, "a"}, {2, .2, "b"}}, true);
    const auto names = clip.update(.7);
    CHECK(names == std::vector<std::string>({"a", "b", "a", "b", "a"}));
    CHECK_EQ(clip.frame(), 2);
    clip.paused = true;
    CHECK(clip.update(.3).empty());
    clip.reset();
    CHECK(!clip.paused && !clip.finished() && clip.frame() == 1);
    CHECK(rejects([&] { clip.update(-.1); }));
    CHECK(rejects([] { Animation bad({{1, std::numeric_limits<double>::quiet_NaN(), ""}}, false); }));
    Animation once({{3, .15, "end"}}, false);
    for (int i = 0; i < 8; ++i) CHECK(once.update(1. / 60).empty());
    CHECK_EQ(once.update(1. / 60).size(), size_t(1));
    CHECK(once.finished() && once.update(1).empty());
}

TEST(light_cache_respects_view_cone_and_occlusion) {
    auto grid = std::make_shared<geometry::Grid>(std::vector<std::string>{"..#.", "...."}, '#');
    Light lamp(grid, 8, 24);
    Raster dst(32, 16);
    lamp.draw(dst, 10, 4, {255, 0, 0, 255});
    CHECK_EQ(dst.image().at(10, 4).a, 255);
    CHECK_EQ(dst.image().at(25, 4).a, 0);
    dst.clear();
    lamp.draw(dst, 10, 4, {0, 0, 255, 127}, {0, .4, 3, 0});
    CHECK_EQ(dst.image().at(7, 4).a, 127);
    CHECK_EQ(dst.image().at(6, 4).a, 0);
    CHECK_EQ(dst.image().at(9, 4).b, 255);
    dst.clear();
    lamp.draw(dst, 25, 4, {0, 255, 0, 255});
    CHECK_EQ(dst.image().at(25, 4).g, 255);
    CHECK_EQ(dst.image().at(5, 4).a, 0);
    dst.clear();
    lamp.draw(dst, 19, 4, {255, 255, 255, 255});
    CHECK_EQ(dst.image().at(19, 4).a, 0);
    lamp.draw(dst, 2, 4, {255, 255, 255, 255}, {0, 0, INT_MIN, 0});
    CHECK_EQ(dst.image().at(2, 4).a, 0);
}

TEST(particle_pool_is_bounded_reproducible_and_time_based) {
    Particles a(20, 41), b(20, 41);
    Burst burst;
    burst.life = 1;
    burst.color = {255, 120, 0, 220};
    burst.gravity = 30;
    burst.trail = .04;
    CHECK_EQ(a.emit(15, 15, 200, burst), 20);
    CHECK_EQ(b.emit(15, 15, 20, burst), 20);
    CHECK_EQ(b.emit(15, 15, 1, burst), 0);
    a.update(.25);
    b.update(.125);
    b.update(.125);
    Raster one(32, 32), two(32, 32);
    a.draw(one, 0, 0);
    b.draw(two, 0, 0);
    CHECK(same(one, two));
    CHECK(!same(one, Raster(32, 32)));
    a.update(1);
    CHECK_EQ(a.count(), 0);
    CHECK_EQ(a.emit(0, 0, 4, burst), 4);
    a.clear();
    CHECK_EQ(a.count(), 0);
    burst.life = 0;
    CHECK(rejects([&] { a.emit(0, 0, 1, burst); }));
}

TEST(continuous_collision_hits_thin_wall_and_uses_remaining_time) {
    physics::World world(0, 2);
    int a = world.add({-500,0,2,2,0,10000,0,1,1});
    int b = world.add({0,0,.1,50,0,0,0,0});
    const auto hits = world.step(.1);
    CHECK_EQ(hits.size(), 1u);
    CHECK_EQ(hits[0].b, b);
    CHECK(std::abs(hits[0].t-.049895) < 1e-8);
    CHECK(std::abs(world.body(a).x+502.1) < 1e-5);
    CHECK_EQ(world.body(a).vx,-10000);
    CHECK_EQ(world.remaining(),0);
}

TEST(rotated_box_deflects_and_grid_deduplicates_contacts) {
    physics::World world;
    int a = world.add({-10,0,1,1,0,20,0,1,1});
    int wall = world.add({0,0,1,30,0,0,0,0});
    world.rotate(wall, std::acos(-1.)/4);
    CHECK_EQ(world.step(1).size(),1u);
    CHECK(std::abs(world.body(a).vx) < 1e-7);
    CHECK(std::abs(world.body(a).vy+20) < 1e-7);
    CHECK(world.remove(wall));
    CHECK(!world.remove(wall));
}

TEST(simultaneous_hits_use_body_order_across_grid_sizes) {
    for (double cell : {1., 32., 1e6}) {
        physics::World world(0, cell);
        // 右侧先创建，反转空间扫描顺序。两次碰撞恰好都在第 0.5 秒。
        for (double x : {100., -100.}) {
            world.add({x,0,1,1,0,8,0,1,1});
            world.add({x+5,0,1,4,0,0,0,0});
        }
        auto hits = world.step(1);
        CHECK_EQ(hits.size(), 2u);
        if (hits.size() != 2) continue;
        CHECK(hits[0].a == 1 && hits[0].b == 2 && hits[0].t == .5);
        CHECK(hits[1].a == 3 && hits[1].b == 4 && hits[1].t == .5);
        CHECK_EQ(world.body(1).vx, -8);
        CHECK_EQ(world.body(3).vx, -8);
    }
}

TEST(swept_grid_includes_exact_end_of_step_and_bounds_contact_storms) {
    physics::World world(0, 1);
    world.add({-5,0,2,1,0,4,0,1,1});
    world.add({1,0,2,1000000,0,0,0,0});
    const auto hits = world.step(1);
    CHECK_EQ(hits.size(), 1u);
    CHECK_EQ(world.body(1).vx, -4);
    physics::World corridor;
    corridor.add({0,0,1,1,0,10000,0,1,1});
    for (double x : {-2., 2.}) corridor.add({x,0,1,4,0,0,0,0});
    CHECK_EQ(corridor.step(1).size(), 64u);
    CHECK(corridor.remaining() > 0 && corridor.remaining() < 1);
}

TEST(swept_grid_matches_all_pairs_in_a_single_cell) {
    // 对照组全部放到一个大格内，每轮枚举所有候选对。小格筛选不能漏掉
    // 旋转盒、反弹后的二次碰撞，也不能改变同时接触的先后次序。
    std::mt19937 rng(59491);
    for (int trial = 0; trial < 24; ++trial) {
        physics::World grid(9, 1 + trial), reference(9, 1e6);
        for (int i = 0; i < 24; ++i) {
            physics::Body body;
            body.x = 10000 + rng() % 80;
            body.y = 10000 + rng() % 80;
            body.w = 1 + rng() % 8;
            body.h = 1 + rng() % 8;
            body.angle = (rng() % 360) * .017453292519943295;
            body.vx = int(rng() % 301) - 150;
            body.vy = int(rng() % 301) - 150;
            body.mass = i % 5 == 0 ? 0 : 1;
            body.bounce = .8;
            grid.add(body);
            reference.add(body);
        }
        for (int step = 0; step < 30; ++step) {
            const auto actual = grid.step(1. / 60);
            const auto expected = reference.step(1. / 60);
            CHECK_EQ(grid.remaining(), reference.remaining());
            CHECK_EQ(actual.size(), expected.size());
            if (actual.size() != expected.size()) break;
            for (size_t i = 0; i < actual.size(); ++i) {
                const auto& a = actual[i];
                const auto& b = expected[i];
                CHECK(a.a == b.a && a.b == b.b && a.t == b.t && a.nx == b.nx && a.ny == b.ny);
            }
        }
    }
}

TEST(contact_exchanges_momentum_and_supports_gravity) {
    physics::World w(10);
    int a = w.add({0,0,1,1,0,0,0,2,1});
    int b = w.add({5,0,1,1,0,0,0,2});
    w.impulse(a,12,0);
    CHECK_EQ(w.step(1).size(),1u);
    CHECK_EQ(w.body(a).vx,0);
    CHECK_EQ(w.body(b).vx,6);
    CHECK_EQ(w.body(b).vy,10);
    physics::World floor(50);
    int block = floor.add({0,0,2,2});
    floor.add({0,2,4,2,0,0,0,0});
    for (int i = 0; i < 120; ++i) floor.step(1./60);
    CHECK(std::abs(floor.body(block).y) < 1e-6);
    CHECK_EQ(floor.body(block).vy,0);
}
