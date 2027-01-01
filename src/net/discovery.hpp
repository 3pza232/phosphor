#pragma once

#include "net/net.hpp"
#include <atomic>

namespace phos::net {
inline constexpr char kDiscoveryMagic[] = "PHOSPT";
std::vector<Net::Discovered> discover_scan(int port, int timeout_ms, const std::atomic<bool>* stopped);
} // namespace phos::net
