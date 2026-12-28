#include "app/app.hpp"

#include "core/json_lite.hpp"
#include "core/log.hpp"

#include <utility>

namespace phos {

void App::load_cart_path(const std::string& path) {
    if (path.empty()) return;

    console_.reset_samples();
    timing_.reset();
    audio_.stop_music();  // 上一张卡带的音乐到此为止
    net_.stop();          // 联机随卡带生命周期：换卡/重载都先收线，端口不跨卡带留
    arm_script_binding(std::make_unique<Cartridge>());
    host_.time = 0.0;
    host_.layers.reset(host_.content_w, host_.content_h);  // 层随卡带：新卡带从零开始
    display_state_.reset_chrome(host_.content_w, host_.content_h);  // 主机 chrome 铺满内容区（每帧重画）
    input_.release_all();
    input_.pointer.capture = false;
    agent_.pending_releases.clear();
    capture_escape_ = false;    // Esc 接管随上一张卡带一起收（phos.sys.capture_escape）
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
    net_.stop();  // 拔卡即离线（端口/线程随卡带一起收）
    if (cart()) {
        eject_collapse_ = kEjectCollapseTime;  // 拔卡仪式：画面收缩熄灭
        audio_.set_paused(false);              // 保证拔卡音能听到
        audio_.stop_music();
        play_event("eject");
        if (!shelf_playback_.active()) sound_state_.play_shelf(audio_);
        log::info("cart ejected");
        control_.send_event("cart.ejected", "");
    }
    cart_path_.clear();
    // 拔卡回到系统界面；开机期间拔卡保持 boot（不打断开机动画）
    if (playing()) mode_ = Mode::shelf;
    capture_escape_ = false;  // Esc 接管随卡带一起收：否则拔卡后系统界面再也收不到 Esc
    host_.panel_w = 0;
    clear_host_cart();  // 重置绑定：先清 HostContext、再销毁卡带（所有权在绑定里）
    host_.layers.reset(host_.content_w, host_.content_h);  // 层随卡带销毁
    console_.reset_samples();
    timing_.reset();  // 卡带逐帧耗时归零：否则拔卡后 state.query 还报着上一张的耗时
    shell_.set_lamps_solid(false);
    input_.release_all();
    input_.pointer.capture = false;
    agent_.pending_releases.clear();
}

void App::clear_host_cart() {
    script_binding_.reset();
}

void App::arm_script_binding(std::unique_ptr<Cartridge> cart) {
    if (!script_binding_) {
        script_binding_ = std::make_unique<HostCartBinding>(host_, std::move(cart), [this] {
            toasts_.clear();
            scene_audio_paused_ = false;
        });
        return;
    }
    script_binding_->replace_cart(std::move(cart));
}

} // namespace phos