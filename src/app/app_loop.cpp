#include "app/app.hpp"

#include "core/composition.hpp"
#include "core/log.hpp"
#include "core/version.hpp"
#include "platform/window.hpp"
#include "render/renderer.hpp"

#include <chrono>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <thread>

namespace phos {

namespace {

/// F12 截图路径：运行目录下 screenshots/<本地时间戳>.png（带毫秒，避免同秒覆盖）
std::string screenshot_file_path() {
    const auto now = std::chrono::system_clock::now();
    const std::time_t seconds = std::chrono::system_clock::to_time_t(now);
    std::tm local{};
#ifdef _WIN32
    localtime_s(&local, &seconds);
#else
    localtime_r(&seconds, &local);
#endif
    const long long millis =
        std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count() %
        1000;
    char stamp[32];
    std::snprintf(stamp, sizeof(stamp), "%04d%02d%02d-%02d%02d%02d-%03lld",
                  local.tm_year + 1900, local.tm_mon + 1, local.tm_mday, local.tm_hour,
                  local.tm_min, local.tm_sec, millis);
    return std::string("screenshots/") + stamp + ".png";
}

} // namespace

bool App::start_session(const CliOptions& opts) {
    if (opts.cart) {
        load_cart_path(*opts.cart);
        if (!playing()) {
            std::fprintf(stderr, "ERROR: cart load failed: %s\n", last_error_.c_str());
            return false;
        }
    }
    // 监听线程接受连接后立即发 hello。只有入口和 init 均成功才可报告就绪。
    if (opts.control && *opts.control > 0) {
        std::string err;
        if (control_.start(static_cast<uint16_t>(*opts.control), err)) {
            std::fprintf(stderr, "control channel listening on 127.0.0.1:%d\n", *opts.control);
            log::info("control channel listening on 127.0.0.1:" + std::to_string(*opts.control));
        } else {
            log::warn("control channel unavailable: " + err);
        }
    }
    return true;
}

int App::run_headless(const CliOptions& opts) {
    agent_.stepping = opts.start_stepping;
    if (!start_session(opts)) return 2;
    if (opts.start_stepping && !control_.running()) return 2;

    // headless 不初始化音频设备（agent/CI 场景保持静音且零设备依赖）
    // 帧预算：显式 --frames 优先；否则有控制通道时无限运行（由 agent 结束），无通道时跑 1 秒
    long budget = opts.frames;
    if (budget < 0 && !control_.running()) budget = kLogicFps;

    using clock = std::chrono::steady_clock;
    auto last = clock::now();
    // 帧预算按"本次运行推进了多少帧"算：起点记下，只判差量。不再另立一个与 frame_count_
    // 并行递增的计数器（两份计数正是漂移的来源）；两者起点同为 0，dump 的帧号因此不变
    const long start_frame = frame_count_;

    while (!quit_) {
        const bool was_stepping = agent_.stepping;
        poll_control();
        if (quit_) break;
        if (budget >= 0 && frame_count_ - start_frame >= budget) {
            if (agent_.pending_steps > 0) {
                agent_.pending_steps = 0;
                complete_step_request();
            }
            break;
        }
        if (was_stepping && !agent_.stepping) last = clock::now();
        if (agent_.stepping && !control_.running()) return 2;
        if (agent_.stepping && agent_.pending_steps <= 0) {
            control_.wait_for_command();
            continue;
        }

        // 无头没有窗口/渲染器；无头的单步由 agent_.stepping 决定
        // （与窗口批处理路径的 consumes_step 是同一个语义）
        step_frame(opts, nullptr, nullptr, agent_.stepping);

        // 实时（非单步）且带控制通道时按逻辑帧率节流，避免空转吃满 CPU
        if (control_.running() && !control_time_driven()) {
            last += std::chrono::duration_cast<clock::duration>(
                std::chrono::duration<float>(kLogicStep));
            std::this_thread::sleep_until(last);
        }
    }

    write_final_outputs(opts);
    return 0;
}

void App::save_screenshot_shortcut() {
    std::error_code ec;
    std::filesystem::create_directories(data_prefix_ + "screenshots", ec);
    int width = 0, height = 0;
    std::string error;
    const std::string path = data_prefix_ + screenshot_file_path();
    const bool ok = !ec && write_screenshot(path, width, height, error);
    const bool english = config_.language == "en";
    if (ok) {
        log::info("screenshot saved: " + path + " (" + std::to_string(width) + "x" +
                  std::to_string(height) + ")");
        toasts_.push((english ? "Screenshot saved: " : "截图已保存：") + path);
    } else {
        const std::string reason = ec ? ec.message() : error;
        log::warn("screenshot failed: " + reason);
        toasts_.push((english ? "Screenshot failed: " : "截图失败：") + reason);
    }
}

void App::poll_window(Window& window) {
    window.poll_events();
    const auto view = frame_view();
    const auto frame = view.cabinet.bounds(view.base->width() * font_px_, view.base->height() * font_px_);
    window.sync_pointer(playing() && !console_.open, frame.w, frame.h,
                        frame.x + view.content.x * font_px_, frame.y + view.content.y * font_px_,
                        font_px_, view.content.w, view.content.h);
    // 重绑定捕获：key_callback 只把物理键名交到这里，不注入游戏；交给 Shell 决定写哪一项
    if (!captured_physical_key_.empty()) {
        shell_.on_key_captured(captured_physical_key_);
        captured_physical_key_.clear();
    }
    poll_control();

    // agent 切换 实时/单步 时标题随之变化（只在变化时调 GLFW，避免每帧设置）
    if (const std::string title = window_title_for_state(); title != window_title_) {
        window_title_ = title;
        window.set_title(title);
    }

    if (console_flag_) {
        console_flag_ = false;
        if (console_.open) {
            console_.open = false;
        } else {
            std::string error;
            console_.open = console_.init(window.handle(), fonts_.files(), error);
            if (!console_.open) log::warn(error);
        }
    }

    if (escape_flag_) {
        escape_flag_ = false;
        handle_escape();
    }
    input_blocked_ = console_.open && console_.wants_input();
    if (settings_flag_) {
        settings_flag_ = false;
        shell_.open_settings();
    }
    if (screenshot_flag_) {
        screenshot_flag_ = false;
        save_screenshot_shortcut();
    }
}

void App::advance_window(const CliOptions& opts, Renderer& renderer, Window& window,
                         float dt, float& accumulator) {
    // 暂停时只呈现上次完整的画面，不重入 Lua、清图层或消耗输入边沿。
    // 不积累暂停期间的墙钟时间。控制通道接管时，调试台不能吞掉 time.step。
    const bool local = console_.open && playing() && !control_time_driven();
    if (!local) console_.paused = false;
    const bool paused = local && console_.paused;
    audio_.set_host_paused(paused);
    const bool step = console_.step_requested;
    console_.step_requested = false;
    if (paused) {
        accumulator = 0.0f;
        if (step && !quit_ && !window.should_close())
            step_frame(opts, &renderer, &window, /*consumes_step=*/false);
        return;
    }

    // 单步只消费请求帧，切回实时后从零累积墙钟时间。
    if (control_time_driven()) {
        accumulator = 0.0f;
        while (agent_.pending_steps > 0) {
            // 一批里也要能被"关窗 / 退出 / 帧预算"打断：一次 time.step 要几百帧时，
            // 把这些检查推到批末就等于期间点关闭没有反应。停下前先回包，
            // 否则 agent 会等一个永远不会来的响应
            if (quit_ || window.should_close() ||
                (opts.frames > 0 && frame_count_ >= opts.frames)) {
                agent_.pending_steps = 0;
                complete_step_request();
                break;
            }
            step_frame(opts, &renderer, &window, /*consumes_step=*/true);
        }
    } else {
        accumulator += dt;
        while (accumulator >= kLogicStep && !quit_ && !window.should_close() &&
               (opts.frames <= 0 || frame_count_ < opts.frames)) {
            accumulator -= kLogicStep;
            step_frame(opts, &renderer, &window, /*consumes_step=*/false);
        }
    }
}

void App::present_window(Renderer& renderer, Window& window) {
    // 窗口尺寸可能刚被"改字号 / 换主题"改过（handle_intent 在 advance 之后才 resize）：
    // present 前重新对齐帧缓冲尺寸，否则这一帧的视口仍是旧尺寸，画面会露出一条黑边
    renderer.set_framebuffer_size(window.framebuffer_width(), window.framebuffer_height());
    renderer.set_crt(frame_crt());
    renderer.present(frame_view());
    // frame.read 的读回点：本帧已画完、尚未 swap。放在调试台之前，
    // 读回的是卡带画面本身，不含仪表盘
    complete_frame_read(&renderer);
    if (console_.open) {
        DebugInfo info;
        fill_debug_info(info);
        console_.render(info);
        renderer.set_crt(display_state_.crt());  // 仪表盘可直接调参并即时生效
        // 调试台改过的卡带参数：帧末写回（不在渲染中途改卡带状态）。
        // 参数在**分组树**里，递归收"改过的"叶子，按它们各自登记的下标写回
        if (cart()) {
            std::vector<const DebugParam*> changed;
            auto collect = [&changed](const DebugGroup& group, auto&& self) -> void {
                for (const DebugParam& p : group.params)
                    if (p.changed) changed.push_back(&p);
                for (const DebugGroup& sub : group.groups) self(sub, self);
            };
            collect(params_root_, collect);
            for (const DebugParam* p : changed)
                cart()->debug_param_write(p->index, p->value);
        }
    }
    // 面板关闭时卸下回调并回收字库，防止 ImGui 在不绘制时继续积压输入事件。
    if (!console_.open) {
        console_.shutdown();
        input_blocked_ = false;
    }
    // 输入法开关：本帧有框声明要中文就打开系统输入法，否则关（见 HostContext::ime_wanted）。
    // 只在本机（Windows）实现；其它平台是空操作。非 Windows 下中文输入本就由各自的 IM 框架管
    window.set_ime_enabled(host_.ime_wanted);
    window.swap_buffers();
}

int App::run_windowed(const CliOptions& opts) {
    std::string error;
    const WindowHandlers handlers{&input_,
                                  &escape_flag_,
                                  &settings_flag_,
                                  &screenshot_flag_,
                                  &console_flag_,
                                  &input_blocked_,
                                  &capture_escape_,
                                  nullptr,  // keyboard_down（Window 内部回填）
                                  nullptr,  // gamepad_down（Window 内部回填）
                                  &input_bindings_,
                                  &capture_next_key_,
                                  &captured_physical_key_,
                                  &console_.open};
    Window window = Window::create(window_bounds().w, window_bounds().h,
                                   kProductName, handlers, error, {false, "theme/icon/phosphor-shell.png"});
    if (!window.valid()) {
        std::fprintf(stderr, "ERROR: %s\n", error.c_str());
        return 3;
    }

    Renderer renderer;
    if (!renderer.init(fonts_.files(), font_px_, font_px_, error)) {
        std::fprintf(stderr, "ERROR: %s\n", error.c_str());
        return 3;
    }
    renderer.set_crt(display_state_.crt());
    // 磁带码 Y/P：Shell 只收字符串，剪贴板读写留在平台窗口层
    shell_.set_clipboard_hooks(
        [&window] { return window.clipboard_text(); },
        [&window](const std::string& text) { window.set_clipboard_text(text); });

    // 字形度量交给 API 层（phos.text.ink_box）：与绘制同一份图集度量。
    // 无头模式不装它，调用方退回整格宽
    host_.glyph_metrics = [&renderer](char32_t cp) { return renderer.ink_box(cp); };

    // 回调捕获了当前窗口和渲染器。插卡失败等提前退出也必须先解除绑定。
    struct Session {
        App& app;
        ~Session() {
            app.host_.glyph_metrics = nullptr;
            app.shell_.set_clipboard_hooks({}, {});
            app.console_.shutdown();
        }
    } session{*this};

    if (!start_session(opts)) return 2;
    // 标题栏写明"谁在操作"：人看着窗口就知道是 agent 接管，还是自己在玩
    window_title_ = window_title_for_state();
    window.set_title(window_title_);

    using clock = std::chrono::steady_clock;
    auto last = clock::now();
    float accumulator = 0.0f;

    while (!quit_ && !window.should_close()) {
        if (opts.frames > 0 && frame_count_ >= opts.frames) break;

        poll_window(window);
        const auto now = clock::now();
        float dt = std::chrono::duration<float>(now - last).count();
        last = now;
        if (dt > 0.25f) dt = 0.25f;  // 切出窗口后的时间爆炸保护
        if (dt > 0.0f) fps_ = fps_ * 0.9f + (1.0f / dt) * 0.1f;
        host_.fps = static_cast<int>(fps_ + 0.5f);  // 卡带侧 phos.sys.fps() 要的是真实帧率

        advance_window(opts, renderer, window, dt, accumulator);
        present_window(renderer, window);

        // 按刷新率限制渲染，单步请求无需等待真实时间。
        if (!control_time_driven() && config_.fps > 0) {
            const auto budget = std::chrono::duration_cast<clock::duration>(
                std::chrono::duration<float>(1.0f / static_cast<float>(config_.fps)));
            const auto deadline = last + budget;
            const auto slack = std::chrono::milliseconds(1);
            if (clock::now() + slack < deadline) std::this_thread::sleep_until(deadline - slack);
            while (clock::now() < deadline) {
            }
        }
    }

    write_final_outputs(opts);
    return 0;
}

} // namespace phos
