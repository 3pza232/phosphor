#include "agent/debug_console.hpp"
#include "core/json_lite.hpp"

#include <imgui.h>
#include <backends/imgui_impl_glfw.h>
#include <backends/imgui_impl_opengl3.h>

#include <algorithm>
#include <cmath>

namespace phos {

namespace {

/// 递归画一组参数：本层滑条 + 子组（**CollapsingHeader** 折叠块，默认关闭，与其它分区一致）。
/// ID 一律用**稳定的路径字符串**（`###` 后缀），**绝不能用节点地址**——参数树每帧重建、
/// 地址每次都变，用地址当 ID 会让 ImGui 每帧都当成"新节点"，于是"点开→瞬间又关闭"
void draw_params(DebugGroup& group, const std::string& path) {
    for (DebugParam& p : group.params) {
        if (!p.readable) {
            ImGui::TextDisabled("%s  (unreadable)", p.name.c_str());
            continue;
        }
        const std::string id = p.name + "###" + path + "/" + p.name;
        if (p.kind == DebugKind::boolean) {
            bool on = p.value != 0.0f;
            if (ImGui::Checkbox(id.c_str(), &on)) {
                p.value = on ? 1.0f : 0.0f;
                p.changed = true;
            }
        } else if (p.kind == DebugKind::integer) {
            int v = std::isfinite(p.value) ? static_cast<int>(std::lround(p.value)) : 0;
            if (ImGui::SliderInt(id.c_str(), &v, static_cast<int>(p.min), static_cast<int>(p.max))) {
                p.value = static_cast<float>(v);
                p.changed = true;
            }
        } else if (ImGui::SliderFloat(id.c_str(), &p.value, p.min, p.max, "%.3f")) {
            p.changed = true;
        }
    }
    for (DebugGroup& sub : group.groups) {
        const std::string sub_path = path + "/" + sub.label;
        const std::string id = sub.label + "###" + sub_path;  // ### 之后才是（稳定的）ID
        if (ImGui::CollapsingHeader(id.c_str())) draw_params(sub, sub_path);
    }
}

} // namespace

bool DebugConsole::init(GLFWwindow* window, const std::vector<std::string>& font_files,
                        std::string& err) {
    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    ImGui::StyleColorsDark();
    auto& style = ImGui::GetStyle();
    style.WindowPadding = {16, 14};
    style.ItemSpacing = {9, 8};
    style.FramePadding = {7, 5};
    style.WindowRounding = style.FrameRounding = 5;
    style.Colors[ImGuiCol_WindowBg] = ImVec4(.055f, .065f, .10f, .98f);
    style.Colors[ImGuiCol_TitleBgActive] = ImVec4(.08f, .21f, .20f, 1.f);
    style.Colors[ImGuiCol_Header] = ImVec4(.13f, .16f, .22f, 1.f);
    style.Colors[ImGuiCol_HeaderHovered] = ImVec4(.17f, .29f, .32f, 1.f);
    style.Colors[ImGuiCol_PlotLines] = style.Colors[ImGuiCol_SliderGrab] =
        style.Colors[ImGuiCol_CheckMark] = ImVec4(.42f, .95f, .75f, 1.f);

    // 仪表盘布局不需要跨会话记忆，关掉 ImGui 的 imgui.ini：
    // 程序包目录只应出现主机自己的文件（config.json / saves/），
    // 不该因为"开了一次调试面板"就多出一个 ini
    ImGuiIO& io = ImGui::GetIO();
    io.IniFilename = nullptr;

    // 面板会显示卡带注册的**中文**参数名，而 ImGui 默认字体没有 CJK 字形（会显示成 ????）。
    // 用引擎字体链合并出一份面板字体：主字体给 ASCII 观感、回退字体（font-cn）补 CJK。
    // ImGui 1.92 的字形是**按需加载**（glyph ranges 已是 legacy，传不传都一样）：合并源里
    // 谁能画出某码点就用谁，故 ranges 传 nullptr 即可。加载失败退回默认字体（中文会显示成 ?）
    if (!font_files.empty()) {
        if (io.Fonts->AddFontFromFileTTF(font_files[0].c_str(), 16.0f, nullptr, nullptr)) {
            for (size_t i = 1; i < font_files.size(); ++i) {
                ImFontConfig merge_cfg;
                merge_cfg.MergeMode = true;
                io.Fonts->AddFontFromFileTTF(font_files[i].c_str(), 16.0f, &merge_cfg, nullptr);
            }
        }
    }

    // install_callbacks=true 时，ImGui 回调链在主机已注册的键盘回调之后
    if (!ImGui_ImplGlfw_InitForOpenGL(window, true)) {
        ImGui::DestroyContext();
        err = "ImGui GLFW 后端初始化失败";
        return false;
    }
    if (!ImGui_ImplOpenGL3_Init("#version 330")) {
        ImGui_ImplGlfw_Shutdown();
        ImGui::DestroyContext();
        err = "ImGui OpenGL3 后端初始化失败";
        return false;
    }
    paused = pause_on_open_;
    watch_open_ = false;
    initialized_ = true;
    return true;
}

void DebugConsole::shutdown() {
    if (!initialized_) return;
    ImGui_ImplOpenGL3_Shutdown();
    ImGui_ImplGlfw_Shutdown();
    ImGui::DestroyContext();
    initialized_ = wants_input_ = open = false;
    reset_samples();
}

void DebugConsole::sample(float ms) {
    costs_[cursor_] = ms;
    cursor_ = (cursor_ + 1) % static_cast<int>(costs_.size());
    count_ = std::min(count_ + 1, static_cast<int>(costs_.size()));
}

void DebugConsole::draw_watch(const DebugInfo& info) {
    const bool en = info.english;
    if (!info.observe) return;
    if (ImGui::IsKeyPressed(ImGuiKey_F8, false)) ImGui::SetNextItemOpen(!watch_open_);
    watch_open_ = ImGui::CollapsingHeader(en ? "Watch   /   phos.observe    F8###watch"
                                             : "变量观察   /   phos.observe    F8###watch");
    if (!watch_open_) return;
    // 连续运行时限频，暂停时立即显示当前帧。参数调节后也可以手动刷新。
    const bool refresh = ImGui::SmallButton(en ? "Refresh" : "刷新");
    const bool stopped = info.agent_stepping || paused;
    const auto now = ImGui::GetTime();
    if (refresh || watched_frame_ < 0 ||
        (watched_frame_ != info.frame && (stopped || now - last_read_ >= .2))) {
        last_read_ = now;
        watched_frame_ = info.frame;
        fields_.clear();
        const auto snapshot = info.observe();
        json::Value state;
        std::string error;
        if (!snapshot.empty() && state.parse(snapshot, error)) {
            if (state.kind == json::Value::Kind::object) {
                for (const auto& [key, value] : state.members)
                    fields_.emplace_back(key, value.dump());
            } else {
                fields_.emplace_back("debug", state.dump());
            }
        }
    }
    ImGui::SameLine();
    ImGui::TextDisabled(en ? "Frame %ld" : "第 %ld 帧", watched_frame_);
    if (fields_.empty()) {
        ImGui::TextDisabled(en ? "No observed values" : "卡带没有提供观察值");
        return;
    }
    if (ImGui::BeginTable("##values", 2, ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersInnerV |
                         ImGuiTableFlags_Resizable | ImGuiTableFlags_ScrollY, ImVec2(0, 160))) {
        ImGui::TableSetupColumn("Key", ImGuiTableColumnFlags_WidthStretch, .37f);
        ImGui::TableSetupColumn("Value", ImGuiTableColumnFlags_WidthStretch, .63f);
        for (const auto& [key, value] : fields_) {
            ImGui::TableNextColumn();
            ImGui::TextUnformatted(key.c_str());
            ImGui::TableNextColumn();
            ImGui::TextWrapped("%s", value.c_str());
        }
        ImGui::EndTable();
    }
}

void DebugConsole::render(const DebugInfo& info) {
    if (!open || !initialized_) {
        wants_input_ = false;
        return;
    }

    ImGui_ImplOpenGL3_NewFrame();
    ImGui_ImplGlfw_NewFrame();
    ImGui::NewFrame();

    const auto& style = ImGui::GetStyle();
    const bool en = info.english;
    const ImVec2 size = ImGui::GetIO().DisplaySize;
    ImGui::SetNextWindowPos(ImVec2(14, 14), ImGuiCond_FirstUseEver);
    ImGui::SetNextWindowSize(ImVec2(std::min(460.f, size.x - 28),
                                    std::min(670.f, size.y - 28)), ImGuiCond_FirstUseEver);
    ImGui::Begin(en ? "PHOSPHOR   /   Diagnostics###dev" : "PHOSPHOR   /   实时调试###dev", &open);
    ImGui::TextColored(style.Colors[ImGuiCol_PlotLines], "%s   /   %s", info.mode.c_str(),
                       info.cart_name.empty() ? "PHOSPHOR" : info.cart_name.c_str());
    ImGui::Text(en ? "Window %.1f FPS    Logic %d Hz    Frame %ld" : "窗口 %.1f FPS    逻辑 %d Hz    第 %ld 帧",
                info.fps, info.logic_hz, info.frame);
    if (!info.cart_error.empty())
        ImGui::TextWrapped("%s", info.cart_error.c_str());
    if (info.agent_stepping) {
        ImGui::TextDisabled(en ? "Agent controls stepping" : "控制通道正在单步驱动");
    } else if (info.playing) {
        if (ImGui::Button(paused ? (en ? "Resume  F9" : "继续  F9") : (en ? "Pause  F9" : "暂停  F9")) ||
            ImGui::IsKeyPressed(ImGuiKey_F9, false)) paused = !paused;
        ImGui::SameLine();
        if (ImGui::Button(en ? "Step  F10" : "单帧  F10") || ImGui::IsKeyPressed(ImGuiKey_F10, false)) {
            paused = true;
            step_requested = true;
        }
        ImGui::SameLine();
        ImGui::Checkbox(en ? "Pause on open" : "打开时暂停", &pause_on_open_);
    }

    draw_watch(info);
    if (ImGui::CollapsingHeader(en ? "Cartridge CPU###cpu" : "卡带 CPU 耗时###cpu", ImGuiTreeNodeFlags_DefaultOpen)) {
        if (count_) {
            auto sorted = costs_;
            const int rank = (count_ * 95 + 99) / 100 - 1;
            std::nth_element(sorted.begin(), sorted.begin() + rank, sorted.begin() + count_);
            const float peak = *std::max_element(sorted.begin(), sorted.begin() + count_);
            ImGui::Text(en ? "P95 %.2f ms   Peak %.2f ms   %d frames" : "P95 %.2f ms   峰值 %.2f ms   最近 %d 帧",
                        sorted[rank], peak, count_);
            ImGui::PlotLines("##cpu", costs_.data(), count_, cursor_ % count_, nullptr,
                             0.f, std::max(1.f, peak * 1.1f), ImVec2(-1, 68));
            ImGui::Text(en ? "Update %.3f   Draw %.3f   Merge %.3f ms" : "更新 %.3f   绘制 %.3f   合成 %.3f ms",
                        info.update_ms, info.draw_ms, info.merge_ms);
            ImGui::TextDisabled(en ? "Lua %d KB   /   Excludes GPU and swap" : "Lua %d KB   /   不含 GPU 和交换缓冲",
                                info.lua_mem_kb);
        } else {
            ImGui::TextDisabled(en ? "Waiting for gameplay frames" : "等待卡带运行并采样");
        }
    }

    if (info.params_root && (!info.params_root->params.empty() || !info.params_root->groups.empty()) &&
        ImGui::CollapsingHeader(en ? "Live parameters###params" : "实时调参###params", ImGuiTreeNodeFlags_DefaultOpen)) {
        ImGui::PushItemWidth(ImGui::GetContentRegionAvail().x * .52f);
        draw_params(*info.params_root, "");
        ImGui::PopItemWidth();
    }

    if (ImGui::CollapsingHeader(en ? "Session###host" : "运行信息###host")) {
        ImGui::Text("%s  %s   %s", info.cart_id.c_str(), info.cart_version.c_str(), info.cart_author.c_str());
        ImGui::Text(en ? "Time %.2f s    Seed %u" : "时间 %.2f 秒    随机种子 %u", info.host_time, info.rng_seed);
        ImGui::Text(en ? "Grid %d x %d    Content %d x %d    Panel %d" : "网格 %d x %d    内容 %d x %d    侧栏 %d",
                    info.grid_w, info.grid_h, info.content_w, info.content_h, info.panel_w);
    }

    if (ImGui::CollapsingHeader(en ? "Shell and CRT###shell" : "外观与显像管###shell")) {
        ImGui::Text("%s  /  %s  /  %s  /  %s", info.skin_name.c_str(), info.boot_name.c_str(),
                    info.shelf_style.c_str(), info.crt_level_name.c_str());
        ImGui::Text(en ? "Music %d%%   SFX %d%%" : "音乐 %d%%   音效 %d%%", info.music_volume, info.sfx_volume);
        if (info.crt) {
            ImGui::SliderFloat(en ? "scanline" : "扫描线", &info.crt->scanline, 0.0f, 1.0f, "%.2f");
            ImGui::SliderFloat(en ? "aperture mask" : "孔径格栅", &info.crt->mask, 0.0f, 1.0f, "%.2f");
            ImGui::SliderFloat(en ? "glow" : "辉光", &info.crt->glow, 0.0f, 1.0f, "%.2f");
            float rgb[3] = {info.crt->tint.r / 255.0f, info.crt->tint.g / 255.0f,
                            info.crt->tint.b / 255.0f};
            if (ImGui::ColorEdit3(en ? "tube tint" : "色调", rgb)) {
                auto to8 = [](float v) {
                    return static_cast<uint8_t>(v < 0.0f ? 0.0f : (v > 1.0f ? 255.0f : v * 255.0f));
                };
                info.crt->tint.r = to8(rgb[0]);
                info.crt->tint.g = to8(rgb[1]);
                info.crt->tint.b = to8(rgb[2]);
            }
        }
    }

    if (ImGui::CollapsingHeader(en ? "Input###keys" : "输入状态###keys")) {
        auto join = [](const std::vector<std::string>& v) {
            std::string out;
            for (size_t i = 0; i < v.size(); ++i) out += (i ? " " : "") + v[i];
            return out.empty() ? std::string("-") : out;
        };
        ImGui::Text(en ? "Held   %s" : "按住   %s", join(info.held_keys).c_str());
        ImGui::Text(en ? "Edges  %s" : "变化   %s", join(info.edge_keys).c_str());
    }

    ImGui::TextDisabled(en ? "Esc  /  Close panel" : "Esc  /  关闭调试台");
    ImGui::End();

    // 仅在真正操作控件（拖动滑块/取色/输入）时占用键盘与鼠标
    wants_input_ = ImGui::IsAnyItemActive();

    ImGui::Render();
    ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
}

} // namespace phos
