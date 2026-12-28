#include "api/host_api.hpp"
#include "api/raster_store.hpp"
#include "cart/cart_files.hpp"

#include <sol/sol.hpp>

#include <atomic>
#include <chrono>
#include <future>
#include <map>

namespace phos {
namespace {

struct Batch {
    std::atomic<bool> cancel{false};
    std::atomic<int> done{0};
    std::map<std::string, std::unique_ptr<Raster>> pending;
};

// 一个脚本同时只允许一批后台解码。工作线程只接触独立的包引用和暂存像素。
class ImageGroup {
public:
    ImageGroup(std::shared_ptr<api::RasterStore> store, const CartFiles& files, sol::table paths)
        : store_(std::move(store)), batch_(std::make_shared<Batch>()) {
        if (!paths.size() || paths.size() > 256) throw std::invalid_argument("expected 1..256 PNG paths");
        for (size_t i = 1, n = paths.size(); i <= n; ++i) {
            auto path = paths.get<std::string>(i);
            if (path.empty() || path.size() > 1024) throw std::invalid_argument("invalid PNG path");
            if (images_.count(path) || batch_->pending.count(path)) continue;
            ++total_;
            if (auto image = store_->lookup(path)) {
                images_[path] = std::move(image);
                ++batch_->done;
            } else batch_->pending.emplace(path, nullptr);
        }
        if (batch_->pending.empty()) return;
        task_ = std::async(std::launch::async, [files, batch = batch_] {
            size_t pixels = 0;
            for (auto& [path, image] : batch->pending) {
                if (batch->cancel) break;
                image = api::RasterStore::read_png(files, path);
                if (!image) throw std::runtime_error("cannot load PNG " + path);
                pixels += image->image().data.size();
                if (pixels > api::RasterStore::limit) throw std::runtime_error("group exceeds pixel budget");
                ++batch->done;
            }
        });
    }

    ~ImageGroup() { release(); }

    void release() {
        if (!batch_) return;
        batch_->cancel = true;
        if (task_.valid()) task_.wait();
        images_.clear();
        batch_.reset();
    }

    bool loading() const { return task_.valid() && batch_ != nullptr; }

    auto poll() {
        if (!batch_) throw std::runtime_error("released image group");
        if (loading() && task_.wait_for(std::chrono::seconds(0)) == std::future_status::ready) {
            try {
                task_.get();
                for (auto& [path, image] : batch_->pending)
                    images_[path] = store_->publish(path, std::move(image));
            } catch (const std::exception& e) {
                error_ = e.what();
                images_.clear();
            }
            batch_->pending.clear();
        }
        return std::make_tuple(!loading() && error_.empty(), batch_->done.load(), total_, error_);
    }

    api::Image image(const std::string& path) const {
        if (!batch_ || loading() || !error_.empty()) throw std::runtime_error("image group not ready");
        const auto it = images_.find(path);
        if (it == images_.end()) throw std::invalid_argument("image not in group");
        return {it->second};
    }

private:
    std::shared_ptr<api::RasterStore> store_;
    std::shared_ptr<Batch> batch_;
    std::map<std::string, std::shared_ptr<const Raster>> images_;
    std::future<void> task_;
    int total_ = 0;
    std::string error_;
};

} // namespace

void register_preload_api(sol::state& lua, HostContext& host,
                          const std::shared_ptr<api::RasterStore>& store) {
    lua.new_usertype<ImageGroup>("phos.ImageGroup", sol::no_constructor,
        "poll", &ImageGroup::poll, "image", &ImageGroup::image, "release", &ImageGroup::release);
    sol::table gfx = lua["phos"]["gfx"];
    gfx["preload"] = [store, &host, active = std::weak_ptr<ImageGroup>{}](sol::table paths) mutable {
        if (!host.cart_files) throw std::runtime_error("no cart files");
        if (auto group = active.lock(); group && group->loading())
            throw std::runtime_error("finish or release the current preload first");
        auto group = std::make_shared<ImageGroup>(store, *host.cart_files, paths);
        active = group;
        return group;
    };
}

} // namespace phos
