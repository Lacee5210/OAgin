#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

namespace sote {

struct InstallInspection {
    bool valid{};
    std::uint32_t expected_data_module_count{32u};
    std::uint32_t valid_data_module_count{};
    std::uint32_t san_file_count{};
    std::uint32_t recognized_smush_san_count{};
    std::uint32_t bitmap_file_count{};
    std::uint32_t recognized_bitmap_count{};
    std::uint32_t wave_file_count{};
    std::uint32_t recognized_wave_count{};
    std::uint32_t ogg_file_count{};
    std::uint32_t recognized_ogg_count{};
    std::vector<std::string> issues;
};

// Read-only structural inspection. DATAxx.DLL files are checked as PE32/I386
// containers, but they are never loaded or executed as Windows modules.
InstallInspection inspect_game_data(const std::filesystem::path& game_directory);

}  // namespace sote
