#pragma once

#include <optional>
#include <string>
#include <vector>

namespace phos::geometry {

struct Point { double x, y; };
struct Box { double x, y, w, h; };
struct Hit {
    double t;
    int nx, ny;
    int column = 0, row = 0;
};

bool overlap(Box a, Box b);
bool circles(Point a, double ra, Point b, double rb);
// 起点 + t * 位移，t 在 [0,1]。起点已在内部时法线为零。
std::optional<Hit> segment(Point start, Point delta, Box box);

class Grid {
public:
    explicit Grid(const std::vector<std::string>& rows, char solid);
    bool blocked(int x, int y) const;
    std::optional<Hit> cast(Point start, Point delta) const;

private:
    int width_, height_;
    std::vector<unsigned char> cells_;
};

} // namespace phos::geometry
