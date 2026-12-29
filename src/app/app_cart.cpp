#include "app/app.hpp"

#include "core/json_lite.hpp"
#include "core/log.hpp"

namespace phos {

void App::load_cart_path(const std::string& path) {
    if (path.empty()) return;

    console_.reset_samples();
    timing_.reset();
    if (!script_binding_) audio_.stop_music();  // 离开卡带架
    script_binding_.emplace(host_);
    display_state_.reset_chrome(host_.content_w, host_.content_h);  // 主机 chrome 铺满内容区（每帧重画）
    agent_.pending_releases.clear();
    host_.rng.seed(rng_seed_);  // RNG 每张卡带从同一起始态开始：卡带间不串随机序列

    if (!cart()->load(path, host_)) {
        last_error_ = cart()->error();
        script_binding_.reset();
        // 加载失败后禁止继续推进空卡带，保留路径供后续重载。
        if (playing()) mode_ = Mode::shelf;
        shell_.show_error(last_error_);
        play_event("error");
        log_cart_error("load failed: " + last_error_);
        control_.send_event("cart.error", "\"message\":" + json::quote(last_error_));
        return;
    }

    cart_path_ = path;
    // 面板宽度由 Cartridge 在跑脚本之前设好（那里才是 manifest 已知的地方）
    mode_ = Mode::playing;
    insert_flash_ = kInsertFlashTime;  // 插卡瞬间的电压闪烁（时长与闪烁共同构成仪式感）
    play_event("insert");

    const CartInfo& info = cart()->info();
    log::info("cart loaded: id=" + info.id + " name=" + info.name.get(false) + " version=" + info.version +
              " sidebar_w=" + std::to_string(cart()->sidebar_width()) + " path=" + cart_path_);
    control_.send_event("cart.loaded", "\"id\":" + json::quote(info.id) +
                                            ",\"path\":" + json::quote(cart_path_));
}


void App::eject_cart() {
    const bool had_cart = cart() != nullptr;
    if (had_cart) script_binding_.reset();  // 开机时拔卡不打断动画
    if (had_cart) {
        eject_collapse_ = kEjectCollapseTime;  // 拔卡仪式：画面收缩熄灭
        play_event("eject");
        if (!shelf_playback_.active()) sound_state_.play_shelf(audio_);
        log::info("cart ejected");
        control_.send_event("cart.ejected", "");
    }
    cart_path_.clear();
    // 拔卡回到系统界面；开机期间拔卡保持 boot（不打断开机动画）
    if (playing()) mode_ = Mode::shelf;
    console_.reset_samples();
    timing_.reset();  // 卡带逐帧耗时归零：否则拔卡后 state.query 还报着上一张的耗时
    shell_.set_lamps_solid(false);
    agent_.pending_releases.clear();
}

} // namespace phos