#pragma once

namespace sol { class state; }

namespace phos {

struct HostContext;

void register_display_api(sol::state& lua, HostContext& host);
void register_input_api(sol::state& lua, HostContext& host);
void register_text_api(sol::state& lua, HostContext& host);
void register_runtime_api(sol::state& lua, HostContext& host);

} // namespace phos
