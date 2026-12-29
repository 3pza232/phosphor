#include "engine/runtime.hpp"

#include <iostream>
#include <stdexcept>
#include <string>

#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#endif

namespace {
void check_transitions(phos::Runtime& game, const std::string& path) {
    for (const auto* key : {"b", "start"}) {
        if (!game.load(path)) throw std::runtime_error(game.error());
        game.input().set_key(key, true);
        const bool update = key[0] == 's';
        if (update && !game.step()) throw std::runtime_error(game.error());
        const char* expected = update ? "deferred exit failure" : "deferred enter failure";
        if (game.step() || game.error().find(expected) == std::string::npos || game.frame_view().base)
            throw std::runtime_error(std::string("expected ") + expected + ", got " + game.error());
    }
    if (!game.load(path) || !game.step() || !game.step()) throw std::runtime_error(game.error());
}

// 进程私有提交量包含分配器保留的空间。报告趋势，不能单凭一次增长判定泄漏。
size_t private_bytes() {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS_EX data{};
    if (GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&data),
                             sizeof(data))) return data.PrivateUsage;
#endif
    return 0;
}
} // namespace

int session_soak(const std::string& path, int rounds) {
    if (rounds < 1 || rounds > 10000) throw std::invalid_argument("expected 1..10000 rounds");
    phos::Runtime game("tests-out/engine/saves", {});
    check_transitions(game, path);
    constexpr int frames = 120;
    for (int i = 1; i <= rounds; ++i) {
        if (!game.load(path)) throw std::runtime_error(game.error());
        if (game.screen().at(0, 0).ch != U'I' || game.screen().at(67, 0).ch != U'|' ||
            game.frame_view().chrome->at(67, 0).ch != U'|')
            throw std::runtime_error("initial frame not visible immediately after load");
        game.input().set_key("a", true);
        for (int j = 0; j < frames; ++j)
            if (!game.step()) throw std::runtime_error(game.error());
        if (!game.layers().active() || !game.captures_escape() || !game.input().pointer.capture ||
            game.screen().at(67, 0).ch != U'|')
            throw std::runtime_error("missing layer, capture or panel before unload");
        game.input().push_text("stale");
        if (i % 3) {
            const bool update = i % 3 == 1;
            game.input().set_key(update ? "x" : "y", true);
            const char* expected = update ? "soak update failure" : "soak draw failure";
            if (game.step() || game.error().find(expected) == std::string::npos)
                throw std::runtime_error("expected script error, got " + game.error());
        } else {
            game.unload();
        }
        if (game.frame_view().base || game.layers().active() || game.captures_escape() ||
            game.input().pointer.capture || game.input().released("a") || !game.input().text().empty() ||
            game.screen().at(67, 0).ch != U' ' || !game.observe().empty() || !game.title().empty())
            throw std::runtime_error("session state escaped unload at round " + std::to_string(i));
        if (i == 1 || i % 10 == 0 || i == rounds)
            std::cout << i << ',' << i * frames << ',' << private_bytes() << '\n';
    }
    return 0;
}
