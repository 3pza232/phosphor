#pragma once

#include "agent/cli.hpp"

namespace phos::cli {

int run_check_cart(const std::string& dir, bool json);
int run_pack(const std::string& dir, const std::string& output, bool json);
int run_create(const CliOptions& opts, const std::string& template_dir);

} // namespace phos::cli
