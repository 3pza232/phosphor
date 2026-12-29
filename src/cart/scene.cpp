#include "cart/scene.hpp"

#include "api/lua_guard.hpp"

namespace phos {

namespace {

bool call_void(const sol::protected_function& fn, std::string& err) {
    if (!fn.valid()) return true;
    lua_guard::BudgetScope budget;
    const sol::protected_function_result result = fn();
    if (!result.valid()) {
        sol::error error = result;
        err = error.what();
        return false;
    }
    return true;
}

} // namespace

bool SceneStack::push(SceneEntry entry, std::string& err) {
    return submit({Action::push, std::move(entry)}, err);
}

bool SceneStack::pop(sol::object result, std::string& err) {
    return submit({Action::pop, {}, std::move(result)}, err);
}

void SceneStack::clear() {
    std::string err;
    submit({Action::clear}, err);
}

bool SceneStack::submit(Pending op, std::string& err) {
    if (busy_) {
        // on_enter 与 on_exit 也能触发切换。限制一次回调链，防止无限推入再弹出。
        if (pending_.size() >= 64) {
            overflow_ = true;
            err = "too many deferred scene transitions";
            return false;
        }
        pending_.push_back(std::move(op));
        return true;
    }
    busy_ = true;
    return finish(apply(std::move(op), err), err);
}

bool SceneStack::apply(Pending op, std::string& err) {
    if (op.action == Action::clear) {
        scenes_.clear();
        return true;
    }
    if (op.action == Action::push) {
        if (scenes_.size() >= kMaxDepth) {
            err = "scene stack is full (max " + std::to_string(kMaxDepth) + ")";
            return false;
        }
        if (!call_void(op.entry.on_enter, err)) return false;
        op.entry.skip_update = true;
        scenes_.push_back(std::move(op.entry));
        return true;
    }
    if (scenes_.empty()) {
        err = "scene stack is empty";
        return false;
    }
    SceneEntry entry = std::move(scenes_.back());
    scenes_.pop_back();
    if (!entry.on_exit.valid()) return true;
    lua_guard::BudgetScope budget;
    const sol::protected_function_result called =
        op.result.valid() ? entry.on_exit(op.result) : entry.on_exit();
    if (!called.valid()) {
        sol::error error = called;
        err = error.what();
        return false;
    }
    return true;
}

bool SceneStack::finish(bool ok, std::string& err) {
    // apply 可能继续入队。按值移出当项，避免扩容使正在执行的回调失效。
    for (size_t i = 0; ok && !overflow_ && i < pending_.size(); ++i)
        ok = apply(std::move(pending_[i]), err);
    if (ok && overflow_) {
        err = "too many deferred scene transitions";
        ok = false;
    }
    pending_.clear();
    overflow_ = false;
    busy_ = false;
    return ok;
}

SceneEntry* SceneStack::top() { return scenes_.empty() ? nullptr : &scenes_.back(); }
const SceneEntry* SceneStack::top() const { return scenes_.empty() ? nullptr : &scenes_.back(); }

bool SceneStack::pause_world() const {
    for (const SceneEntry& scene : scenes_)
        if (scene.pause_world) return true;
    return false;
}

bool SceneStack::wants_audio_pause() const {
    for (const SceneEntry& scene : scenes_)
        if (scene.audio_pause) return true;
    return false;
}

bool SceneStack::update(float dt, std::string& err) {
    SceneEntry* scene = top();
    if (!scene || !scene->update.valid()) return true;
    if (scene->skip_update) {
        // 压栈那一帧按键还停在"按下"状态：此刻调 update 会立刻把同一个键当成关闭
        scene->skip_update = false;
        return true;
    }
    busy_ = true;
    lua_guard::BudgetScope budget;
    const sol::protected_function_result result = scene->update(dt);
    if (!result.valid()) {
        sol::error error = result;
        err = error.what();
    }
    return finish(result.valid(), err);
}

bool SceneStack::draw(std::string& err) {
    // push / pop / clear 都在整趟绘制后执行，可以直接遍历，不必逐帧复制 Lua 引用。
    busy_ = true;
    for (const auto& scene : scenes_)
        if (!call_void(scene.draw, err)) return finish(false, err);
    return finish(true, err);
}

} // namespace phos
