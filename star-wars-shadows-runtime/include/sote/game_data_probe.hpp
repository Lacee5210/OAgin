#pragma once
#include <cstddef>
#include <cstdint>
namespace oagin::sote {
enum class SanProbeStatus : std::uint8_t { truncated = 0, not_smush_anim = 1, recognized_smush_anim = 2 };
struct SanHeaderProbe { SanProbeStatus status{SanProbeStatus::truncated}; std::size_t input_size{0}; };
// Recognizes only the outer SMUSH signature and first AHDR chunk tag.
SanHeaderProbe inspect_san_header(const std::uint8_t* bytes, std::size_t size) noexcept;
enum class PeProbeStatus : std::uint8_t { truncated = 0, not_pe = 1, malformed = 2, unsupported_format = 3, valid_no_named_exports = 4, valid_named_exports = 5 };
struct DataModuleProbe {
    PeProbeStatus status{PeProbeStatus::truncated};
    std::uint16_t machine{0};
    std::uint32_t timestamp{0};
    std::uint32_t export_function_count{0};
    std::uint32_t named_export_count{0};
    bool has_get_the_data_stub{false};
    bool has_get_level_stub{false};
};
// Reads PE32/I386 headers and the export-name table without loading code.
DataModuleProbe inspect_data_module_pe32(const std::uint8_t* bytes, std::size_t size) noexcept;
}  // namespace oagin::sote
