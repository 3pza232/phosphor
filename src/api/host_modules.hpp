#pragma once

namespace sol { class state; }

namespace phos {

struct HostContext;

void register_display_api(sol::state& lua, HostContext& host);
void register_graphics_api(sol::state& lua, HostContext& host);
void register_projection_api(sol::state& lua);
void register_physics_api(sol::state& lua);
void register_geometry_api(sol::state& lua);
void register_effects_api(sol::state& lua, HostContext& host);
void register_input_api(sol::state& lua, HostContext& host);
void register_text_api(sol::state& lua, HostContext& host);
void register_runtime_api(sol::state& lua, HostContext& host);

} // namespace phos
