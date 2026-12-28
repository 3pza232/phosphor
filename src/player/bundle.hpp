#pragma once

#include <filesystem>
#include <fstream>
#include <random>
#include <stdexcept>
#include <string_view>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace phos::player {

// 编号与 tools/game_resources.py 对应。资源指针在进程生命周期内有效。
inline std::string_view resource(int id) {
#ifdef _WIN32
    const auto handle = FindResourceW(nullptr, MAKEINTRESOURCEW(id), MAKEINTRESOURCEW(10));
    if (!handle) return {};
    const auto bytes = SizeofResource(nullptr,handle);
    const auto data = LockResource(LoadResource(nullptr,handle));
    if (!data || !bytes) throw std::runtime_error("invalid embedded game resource");
    return {static_cast<const char*>(data),bytes};
#else
    return {};
#endif
}

inline void write_data(const std::filesystem::path& path, std::string_view data) {
    std::ofstream out(path, std::ios::binary);
    out.write(data.data(),data.size());
    out.close();
    if (!out || data.empty()) throw std::runtime_error("cannot write game data");
}

// 仅展开数据文件。存档、截图和当前目录始终属于实际游戏。
class Bundle {
public:
    Bundle() = default;
    Bundle(const Bundle&) = delete;
    Bundle& operator=(const Bundle&) = delete;

    void unpack() {
        namespace fs = std::filesystem;
        std::random_device rng;
        const auto base = fs::temp_directory_path();
        for (int i = 0; i < 8; ++i) {
            auto path = base / ("phos-game-" + std::to_string(rng()) + "-" + std::to_string(rng()));
            if (!fs::create_directory(path)) continue;
            dir_.swap(path);
            write_data(dir_ / "game.phos",resource(210));
            write_data(dir_ / "font.ttf",resource(211));
            write_data(dir_ / "font-cn.otf",resource(212));
            write_data(dir_ / "icon.png",resource(213));
            return;
        }
        throw std::runtime_error("cannot create private game directory");
    }

    std::string path(const char* name) const { return (dir_ / name).string(); }

    ~Bundle() {
        if (dir_.empty()) return;
        std::error_code ec;
        for (auto name : {"game.phos","font.ttf","font-cn.otf","icon.png"})
            std::filesystem::remove(dir_ / name,ec);
        std::filesystem::remove(dir_,ec);
    }

private:
    std::filesystem::path dir_;
};

} // namespace phos::player
