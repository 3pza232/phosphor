#include "core/raster.hpp"
#include "core/geometry.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace phos {

void Pixel::over(Pixel src) {
    if (!src.a) return;
    if (!a || src.a == 255) {
        *this = src;
        return;
    }
    // 实底上的半透明叠加仍是实底。分子分母约去 255 后按原规则取最近整数，
    // 让编译器将热路径中的三次可变除法换成常数除法。
    if (a == 255) {
        auto blend = [alpha = unsigned(src.a)](unsigned s, unsigned d) {
            return static_cast<uint8_t>((s * alpha + d * (255 - alpha) + 127) / 255);
        };
        *this = {blend(src.r, r), blend(src.g, g), blend(src.b, b), 255};
        return;
    }
    const unsigned front = src.a * 255u, back = a * (255u - src.a), sum = front + back;
    auto mix_channel = [&](unsigned s, unsigned d) {
        return static_cast<uint8_t>((s * front + d * back + sum / 2) / sum);
    };
    *this = {mix_channel(src.r, r), mix_channel(src.g, g), mix_channel(src.b, b),
             static_cast<uint8_t>((sum + 127) / 255)};
}

Raster::Raster(int w, int h) {
    if (w <= 0 || h <= 0 || w > kMaxWidth || h > kMaxHeight)
        throw std::invalid_argument("canvas dimensions out of range");
    image_ = {w, h, std::vector<Pixel>(w * h)};
}

Raster::Raster(int w, int h, const uint8_t* rgba, size_t bytes) : Raster(w, h) {
    if (!rgba || bytes != image_.data.size() * sizeof(Pixel))
        throw std::invalid_argument("invalid RGBA buffer");
    for (auto& pixel : image_.data) {
        if (rgba[3]) pixel = {rgba[0], rgba[1], rgba[2], rgba[3]};
        rgba += 4;
    }
}

void Raster::clear(Pixel color) {
    std::fill(image_.data.begin(), image_.data.end(), color);
    std::fill(depth_.begin(), depth_.end(), std::numeric_limits<double>::infinity());
}

void Raster::plot(int x, int y, Pixel color, bool additive) {
    if (x < 0 || y < 0 || x >= width() || y >= height()) return;
    Pixel& dest = image_.data[y * width() + x];
    if (!additive) return dest.over(color);
    if (!color.a) return;
    const int alpha = std::min(255, dest.a + color.a);
    auto sum = [&](int d, int s) {
        return uint8_t(std::min(255, (d*dest.a + s*color.a + alpha/2)/alpha));
    };
    dest = {sum(dest.r,color.r), sum(dest.g,color.g), sum(dest.b,color.b), uint8_t(alpha)};
}

void Raster::rect(int x, int y, int w, int h, Pixel color) {
    if (!color.a || w <= 0 || h <= 0 || x >= width() || y >= height()) return;
    const int right = std::min<int64_t>(width(), int64_t(x) + w);
    const int bottom = std::min<int64_t>(height(), int64_t(y) + h);
    const int left = std::max(0, x);
    if (left >= right) return;
    for (int row = std::max(0, y); row < bottom; ++row) {
        auto first = image_.data.begin() + row * width() + left;
        if (color.a == 255) {
            std::fill_n(first, right - left, color);
        } else {
            for (int i = 0; i < right - left; ++i) first[i].over(color);
        }
    }
}

// 沿主轴在可见范围内插值，屏外端点再远也最多采样一行或一列。
void Raster::line(int x0, int y0, int x1, int y1, Pixel color, bool additive) {
    const bool steep = std::abs(double(y1) - y0) > std::abs(double(x1) - x0);
    if (steep) { std::swap(x0, y0); std::swap(x1, y1); }
    if (x0 > x1) { std::swap(x0, x1); std::swap(y0, y1); }
    const int last = std::min(x1, (steep ? height() : width()) - 1);
    const double slope = x0 == x1 ? 0 : (double(y1) - y0) / (double(x1) - x0);
    for (int x = std::max(0, x0); x <= last; ++x) {
        const int y = static_cast<int>(std::round(y0 + (double(x) - x0) * slope));
        plot(steep ? y : x, steep ? x : y, color, additive);
    }
}

void Raster::disc(int x, int y, int radius, Pixel color, bool falloff, bool additive) {
    if (radius < 0) return;
    if (!radius) return plot(x, y, color, additive);
    const double rr = double(radius) * radius;
    const int right = std::min<int64_t>(width() - 1, int64_t(x) + radius);
    const int bottom = std::min<int64_t>(height() - 1, int64_t(y) + radius);
    const int left = std::max<int64_t>(0, int64_t(x) - radius);
    for (int j = std::max<int64_t>(0, int64_t(y) - radius); j <= bottom; ++j) {
        const double dy = double(j) - y;
        for (int i = left; i <= right; ++i) {
            const double dx = double(i) - x;
            const double d = (dx * dx + dy * dy) / rr;
            if (d > 1) continue;
            Pixel p = color;
            if (falloff) p.a = static_cast<uint8_t>(color.a * (1 - d) * (1 - d) + .5);
            plot(i, j, p, additive);
        }
    }
}

void Raster::light(const geometry::Grid& walls, int tile, int x, int y, int radius, Pixel color) {
    if (tile < 1 || x < 0 || x >= width() || y < 0 || y >= height() ||
        radius < 1 || radius > 640)
        throw std::invalid_argument("light expects a positive tile size, visible center and radius 1..640");
    if (walls.blocked(x / tile, y / tile)) return;
    const geometry::Point origin{(x + .5) / tile, (y + .5) / tile};
    const int rr = radius * radius;
    for (int v = std::max(0, y - radius); v <= std::min(height() - 1, y + radius); ++v) {
        for (int u = std::max(0, x - radius); u <= std::min(width() - 1, x + radius); ++u) {
            const int dx = u - x, dy = v - y;
            const double d = double(dx * dx + dy * dy) / rr;
            if (d >= 1 || walls.cast(origin, {double(dx) / tile, double(dy) / tile})) continue;
            Pixel p = color;
            p.a = static_cast<uint8_t>(color.a * (1 - d) * (1 - d) + .5);
            plot(u, v, p);
        }
    }
}

double Raster::depth(int x, int y) const {
    if (x < 0 || y < 0 || x >= width() || y >= height())
        throw std::invalid_argument("depth outside canvas");
    return depth_.empty() ? std::numeric_limits<double>::infinity() : depth_[y * width() + x];
}

void Raster::triangle(Vertex a, Vertex b, Vertex c, Color color, const Raster* texture, Fog fog) {
    if (texture == this) throw std::invalid_argument("cannot sample the draw target");
    auto valid = [](Vertex v) {
        return std::abs(v.x) <= 1e7 && std::abs(v.y) <= 1e7 &&
               std::isfinite(v.depth) && v.depth > 0 &&
               std::isfinite(v.u) && std::isfinite(v.v);
    };
    if (!valid(a) || !valid(b) || !valid(c))
        throw std::invalid_argument("triangle expects projected vertices with positive depth");
    auto edge = [](Vertex u, Vertex v, double x, double y) {
        return (v.x - u.x) * (y - u.y) - (v.y - u.y) * (x - u.x);
    };
    const double area = edge(a, b, c.x, c.y);
    if (area == 0) return;
    const int x0 = std::max(0, int(std::floor(std::min({a.x,b.x,c.x}))));
    const int y0 = std::max(0, int(std::floor(std::min({a.y,b.y,c.y}))));
    const int x1 = std::min(width(), int(std::ceil(std::max({a.x,b.x,c.x}))));
    const int y1 = std::min(height(), int(std::ceil(std::max({a.y,b.y,c.y}))));
    if (x0 >= x1 || y0 >= y1) return;
    const double ia = 1 / a.depth, ib = 1 / b.depth, ic = 1 / c.depth;
    const double inv_area = 1 / area;
    if (depth_.empty()) depth_.resize(image_.data.size(), std::numeric_limits<double>::infinity());
    for (int y = y0; y < y1; ++y) {
        for (int x = x0; x < x1; ++x) {
            const double u = edge(b,c,x+.5,y+.5) * inv_area;
            const double v = edge(c,a,x+.5,y+.5) * inv_area;
            const double w = edge(a,b,x+.5,y+.5) * inv_area;
            if (u < 0 || v < 0 || w < 0) continue;
            // 屏幕空间线性插值的是相机深度的倒数。
            const double depth = 1 / (u*ia + v*ib + w*ic);
            const int index = y * width() + x;
            if (depth >= depth_[index]) continue;
            Color ink = color;
            if (texture) {
                // 与深度使用同一组重心权重。镂空像素不能挡住后面的几何体。
                auto texel = [&](double s, double t, double r, int size) {
                    double f = (u*ia*s + v*ib*t + w*ic*r) * depth;
                    if (!(f > 0)) return 0;
                    return f >= 1 ? size - 1 : int(f * size);
                };
                const auto p = texture->image().at(texel(a.u,b.u,c.u,texture->width()),
                                                   texel(a.v,b.v,c.v,texture->height()));
                if (p.a < 128) continue;
                ink = {uint8_t(p.r * ink.r / 255), uint8_t(p.g * ink.g / 255),
                       uint8_t(p.b * ink.b / 255)};
            }
            if (fog.rate && depth > fog.start)
                ink = mix(ink, fog.color, float((depth - fog.start) * fog.rate));
            depth_[index] = depth;
            image_.data[index] = Pixel::from(ink);
        }
    }
}

void Raster::sprite(const Raster& src, double x, double y, SpritePose p,
                    int sx, int sy, int w, int h) {
    const double ax = p.scale * p.sx, ay = p.scale * p.sy;
    if (&src == this || w <= 0 || h <= 0 || sx < 0 || sy < 0 ||
        sx > src.width() - w || sy > src.height() - h ||
        (p.previous_weight && (p.previous_x < 0 || p.previous_y < 0 ||
          p.previous_x > src.width() - w || p.previous_y > src.height() - h)) ||
        !(ax >= 1. / 1024 && ax <= 16 && ay >= 1. / 1024 && ay <= 16 &&
          p.scale > 0 && std::isfinite(x) && std::isfinite(y) &&
          std::isfinite(p.angle) && std::abs(p.anchor_x) <= 1e7 && std::abs(p.anchor_y) <= 1e7))
        throw std::invalid_argument("invalid sprite frame, position, pivot or scale");
    if (!p.opacity) return;
    const double left = x - p.anchor_x * ax, top = y - p.anchor_y * ay;
    if (!p.previous_weight && !p.angle && !p.flip_y && ax == ay && ax == int(ax) && !p.tinted &&
        p.multiply.r == 255 && p.multiply.g == 255 && p.multiply.b == 255 &&
        left == std::floor(left) && top == std::floor(top)) {
        if (left >= width() || top >= height() || left <= -w * ax || top <= -h * ay) return;
        blit(src, int(left), int(top), int(ax), p.flip, p.opacity, sx, sy, w, h);
        return;
    }

    // 先截取旋转矩形的屏内包围盒。直角旋转时消除 sin/cos 的舍入残差。
    auto snap = [](double v) { return std::abs(v) < 1e-12 ? 0. : v; };
    const double c = snap(std::cos(p.angle)), s = snap(std::sin(p.angle));
    const double u0 = (w * .5 - p.anchor_x) * ax, v0 = (h * .5 - p.anchor_y) * ay;
    const double cx = x + c*u0 - s*v0, cy = y + s*u0 + c*v0;
    const double rx = (std::abs(c)*w*ax + std::abs(s)*h*ay) * .5;
    const double ry = (std::abs(s)*w*ax + std::abs(c)*h*ay) * .5;
    if (cx + rx <= 0 || cy + ry <= 0 || cx - rx >= width() || cy - ry >= height()) return;
    const int x0 = int(std::max(0., std::floor(cx - rx)));
    const int y0 = int(std::max(0., std::floor(cy - ry)));
    const int x1 = int(std::min(double(width()), std::ceil(cx + rx)));
    const int y1 = int(std::min(double(height()), std::ceil(cy + ry)));
    auto mul = [](int a, int b) { return uint8_t((a * b + 127) / 255); };
    for (int j = y0; j < y1; ++j) {
        const double dy = j + .5 - y;
        for (int i = x0; i < x1; ++i) {
            const double dx = i + .5 - x;
            const double u = (c*dx + s*dy) / ax + p.anchor_x;
            const double v = (c*dy - s*dx) / ay + p.anchor_y;
            if (u < 0 || v < 0 || u >= w || v >= h) continue;
            const int col = p.flip ? w - 1 - int(u) : int(u);
            const int row = p.flip_y ? h - 1 - int(v) : int(v);
            Pixel q = src.image().at(sx + col, sy + row);
            if (p.previous_weight) {
                const Pixel old = src.image().at(p.previous_x + col, p.previous_y + row);
                const int a = old.a * p.previous_weight, b = q.a * (255 - p.previous_weight);
                if (!(a + b)) continue;
                auto mix = [&](int s, int t) { return uint8_t((a*s + b*t + (a+b)/2) / (a+b)); };
                q = {mix(old.r,q.r), mix(old.g,q.g), mix(old.b,q.b), uint8_t((a+b+127)/255)};
            }
            if (!q.a) continue;
            if (p.tinted) q = Pixel::from(p.tint, q.a);
            q.r = mul(q.r, p.multiply.r);
            q.g = mul(q.g, p.multiply.g);
            q.b = mul(q.b, p.multiply.b);
            q.a = mul(q.a, p.opacity);
            image_.data[j * width() + i].over(q);
        }
    }
}

void Raster::blit(const Raster& src, int x, int y, int scale, bool flip, uint8_t opacity,
                  int sx, int sy, int w, int h) {
    if (&src == this || scale < 1 || scale > 16 || sx < 0 || sy < 0 || w <= 0 || h <= 0 ||
        sx > src.width() - w || sy > src.height() - h)
        throw std::invalid_argument("blit expects another canvas, valid frame and scale 1..16");
    if (!opacity || x >= width() || y >= height() || x <= -w * scale || y <= -h * scale) return;
    // 瓦片常用原尺寸复制。先求可见区，整张图只做一次边界检查。
    const int left = std::max(0, -x / scale), top = std::max(0, -y / scale);
    const int right = std::min(w, (width() - x + scale - 1) / scale);
    const int bottom = std::min(h, (height() - y + scale - 1) / scale);
    if (scale == 1) {
        for (int j = top; j < bottom; ++j) {
            auto* dst = &image_.data[(y + j) * width() + x + left];
            const auto* row = &src.image().at(sx, sy + j);
            if (!flip && opacity == 255) {
                for (int i = left; i < right; ++i) {
                    if (row[i].a == 255) dst[i - left] = row[i];
                    else if (row[i].a) dst[i - left].over(row[i]);
                }
                continue;
            }
            // 原尺寸的翻转和透明度只影响取样，不需要为每个像素重复裁剪矩形。
            for (int i = left; i < right; ++i) {
                auto pixel = row[flip ? w - 1 - i : i];
                if (!pixel.a) continue;
                if (opacity != 255) pixel.a = static_cast<uint8_t>((pixel.a * opacity + 127) / 255);
                dst[i - left].over(pixel);
            }
        }
        return;
    }
    for (int j = top; j < bottom; ++j) {
        for (int i = left; i < right; ++i) {
            auto p = src.image().at(sx + (flip ? w - 1 - i : i), sy + j);
            if (!p.a) continue;
            p.a = static_cast<uint8_t>((p.a * opacity + 127) / 255);
            rect(x + i * scale, y + j * scale, scale, scale, p);
        }
    }
}

} // namespace phos
