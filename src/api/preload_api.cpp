#include "api/host_api.hpp"
#include "api/raster_store.hpp"
#include "storage/cart_files.hpp"

#include <sol/sol.hpp>

#include <atomic>
#include <chrono>
#include <future>
#include <map>
#include <optional>

namespace phos {
namespace {

struct Batch {
    std::atomic<bool> cancel{false};
    std::atomic<int> done{0};
    std::map<std::string, std::unique_ptr<Raster>> pending;

    void decode_next(const CartFiles& files, api::RasterStore& store) {
        auto& [path, image] = *next_;
        image = api::RasterStore::read_png(files, path, remaining);
        if (!image) throw std::runtime_error("cannot load PNG " + path);
        const size_t pixels = image->image().data.size();
        remaining -= pixels;
        const size_t staged = store.pending_pixels.fetch_add(pixels) + pixels;
        if (staged > store.peak_pending_pixels.load()) store.peak_pending_pixels = staged;
        ++done;
        ++next_;
    }

    decltype(pending)::iterator next_;
    size_t remaining = api::RasterStore::limit;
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
                // 已命中的源仍由本组持有，整组不可能使用超过活跃配额的像素。
                batch_->remaining -= image->image().data.size();
                images_[path] = std::move(image);
                ++batch_->done;
            } else batch_->pending.emplace(path, nullptr);
        }
        if (batch_->pending.empty()) return;
        batch_->next_ = batch_->pending.begin();
#ifndef PHOS_COOPERATIVE_LOAD
        task_ = std::async(std::launch::async, [batch = batch_, files, store = store_] {
            while (batch->next_ != batch->pending.end() && !batch->cancel) batch->decode_next(files, *store);
        });
#else
        files_ = files;
#endif
    }

    ~ImageGroup() { release(); }

    void release() {
        if (!batch_) return;
        batch_->cancel = true;
#ifndef PHOS_COOPERATIVE_LOAD
        if (task_.valid()) {
            task_.wait();
            // wait 只等待退出。future 的共享状态还可能持有闭包及整批 PNG 和包数据。
            // 立即销毁它，不能让显式 release 的空句柄一直占用这些资源。
            task_ = {};
            store_->pending_pixels = 0;
        }
#else
        if (files_) store_->pending_pixels = 0;
        files_.reset();
#endif
        images_.clear();
        batch_.reset();
    }

    bool loading() const {
#ifdef PHOS_COOPERATIVE_LOAD
        return files_.has_value();
#else
        return task_.valid() && batch_ != nullptr;
#endif
    }

    auto poll() {
        if (!batch_) throw std::runtime_error("released image group");
        if (loading()) {
            try {
#ifdef PHOS_COOPERATIVE_LOAD
                // 浏览器单线程环境每次轮询最多解码一张，期间仍可释放或取消。
                batch_->decode_next(*files_, *store_);
                if (batch_->next_ != batch_->pending.end()) return result();
                files_.reset();
#else
                if (task_.wait_for(std::chrono::seconds(0)) != std::future_status::ready)
                    return result();
                task_.get();
#endif
                for (auto& [path, image] : batch_->pending)
                    images_[path] = store_->publish(path, std::move(image));
            } catch (const std::exception& e) {
#ifdef PHOS_COOPERATIVE_LOAD
                files_.reset();
#endif
                error_ = e.what();
                images_.clear();
            }
            batch_->pending.clear();
            store_->pending_pixels = 0;
        }
        return result();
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
    std::tuple<bool,int,int,std::string> result() const {
        return {!loading() && error_.empty(), batch_->done.load(), total_, error_};
    }

#ifdef PHOS_COOPERATIVE_LOAD
    std::optional<CartFiles> files_;
#else
    std::future<void> task_;
#endif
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
