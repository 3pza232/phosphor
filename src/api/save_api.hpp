#pragma once

namespace sol { class state; }

namespace phos {

struct HostContext;
void register_save_api(sol::state& lua, HostContext& host);

} // namespace phos
