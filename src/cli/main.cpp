#include "cli/commands.hpp"
#include "core/version.hpp"
#include "platform/paths.hpp"

#include <cstdio>
#include <filesystem>

int main(int argc, char** argv) {
    phos::CliOptions opts;
    if (auto err = phos::parse_cli(argc, argv, opts)) {
        if (*err == phos::kVersionRequest) {
            std::printf("PHOSPHOR CLI %s\n", phos::kVersion);
            return 0;
        }
        if (*err != phos::kHelpRequest) {
            std::fprintf(stderr, "%s\n", err->c_str());
            return 2;
        }
    }
    if (opts.create) {
        const auto root = std::filesystem::path(phos::platform::executable_dir());
        return phos::cli::run_create(opts, (root / "devkit/template").string());
    }
    if (opts.check_cart) return phos::cli::run_check_cart(*opts.check_cart, opts.json);
    if (opts.pack) return phos::cli::run_pack(*opts.pack, opts.out.value_or(""), opts.json);
    std::puts("phosphor-cli --new <directory> [--id id] [--name title] [--author name]\n"
              "phosphor-cli --check-cart <directory|file.phos> [--json]\n"
              "phosphor-cli --pack <directory> --out <file.phos> [--json]");
    return argc == 2 && (std::string(argv[1]) == "--help" || std::string(argv[1]) == "-h") ? 0 : 2;
}
