#include "app/cabinet_playback.hpp"

#include "core/log.hpp"
#include <filesystem>

namespace phos {

void CabinetPlayback::load(const Skin& skin, const Palette& palette, const std::string& prefix) {
    const auto& id = skin.cabinet;
    const int width = skin.grid_w(), height = skin.grid_h();
    host_.reset_script();
    script_.reset();
    if (id.empty() || id == "none") return;
    if (!is_valid_cart_id(id)) {
        log::warn("invalid cabinet id: " + id);
        return;
    }
    screen_.resize(width, height);
    host_.screen = &screen_;
    host_.input = &input_;
    host_.palette = &palette;
    host_.content_x = host_.content_y = 0;
    host_.content_w = width;
    host_.content_h = height;
    host_.layers.reset(width, height);
    host_.time = elapsed_ = 0;
    host_.frame = 0;
    host_.rng.seed(1);
    script_ = std::make_unique<Cartridge>();
    const auto dir = "theme/cabinet/" + id;
    std::error_code ec;
    const bool custom = !prefix.empty() && std::filesystem::is_directory(prefix + dir, ec);
    if (!script_->load_cabinet(custom ? prefix + dir : dir, host_, skin.enamel, skin.glass)) {
        log::warn("cabinet " + id + ": " + script_->error());
        host_.reset_script();
        script_.reset();
    } else {
        opening_ = script_->aperture();
    }
}

void CabinetPlayback::tick(float dt) {
    if (!script_) return;
    elapsed_ += dt;
    if (elapsed_ < 1.f / 12) return;
    host_.time += elapsed_;
    ++host_.frame;
    if (!script_->update(elapsed_) || !script_->draw() || !image() || !opening_.fits(*image())) {
        log::warn("cabinet playback failed: " + script_->error());
        host_.reset_script();
        script_.reset();
    }
    elapsed_ = 0;
}

const RasterImage* CabinetPlayback::image() const {
    const auto* layer = script_ ? host_.layers.find("case") : nullptr;
    return layer && layer->visible && layer->has_pixels ? &layer->pixels : nullptr;
}

} // namespace phos
