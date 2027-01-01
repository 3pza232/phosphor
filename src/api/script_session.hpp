#pragma once

#include "core/cart_info.hpp"
#include "core/defaults.hpp"

#include <sol/sol.hpp>
#include <vector>

namespace phos {

/// 当前脚本会话的非拥有接口。文件、存档与场景通过 HostContext 中各自的服务访问。
class ScriptSession {
public:
    virtual bool update(float dt) = 0;
    virtual bool draw() = 0;
    virtual bool scene_pause_world() const = 0;
    virtual bool scene_update(float dt) = 0;
    virtual bool scene_draw() = 0;
    virtual void set_observe(sol::table spec) = 0;
    virtual bool debug_register(Localized name, std::vector<Localized> group, DebugKind kind,
                                sol::protected_function get, sol::protected_function set,
                                float min, float max, float step) = 0;
protected:
    ~ScriptSession() = default;
};

} // namespace phos
