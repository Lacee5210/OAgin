#include "sote/game_data_probe.hpp"
#include <algorithm>
#include <array>
#include <cstring>
#include <cstdint>

namespace oagin::sote {
namespace {

struct Section {
    std::uint32_t virtual_size{0};
    std::uint32_t virtual_address{0};
    std::uint32_t raw_size{0};
    std::uint32_t raw_offset{0};
};

bool range_ok(std::size_t size, std::size_t offset, std::size_t count) noexcept {
    return offset <= size && count <= size - offset;
}

bool read_u16(const std::uint8_t* bytes, std::size_t size, std::size_t offset, std::uint16_t* value) noexcept {
    if (bytes == nullptr || value == nullptr || !range_ok(size, offset, 2)) return false;
    *value = static_cast<std::uint16_t>(bytes[offset]) |
             static_cast<std::uint16_t>(static_cast<std::uint16_t>(bytes[offset + 1]) << 8U);
    return true;
}

bool read_u32(const std::uint8_t* bytes, std::size_t size, std::size_t offset, std::uint32_t* value) noexcept {
    if (bytes == nullptr || value == nullptr || !range_ok(size, offset, 4)) return false;
    *value = static_cast<std::uint32_t>(bytes[offset]) |
             (static_cast<std::uint32_t>(bytes[offset + 1]) << 8U) |
             (static_cast<std::uint32_t>(bytes[offset + 2]) << 16U) |
             (static_cast<std::uint32_t>(bytes[offset + 3]) << 24U);
    return true;
}

bool rva_to_file_offset(std::uint32_t rva, std::size_t required, std::uint32_t size_of_headers,
                        const Section* sections, std::size_t section_count,
                        std::size_t file_size, std::size_t* offset) noexcept {
    if (offset == nullptr || required == 0) return false;
    if (rva < size_of_headers) {
        const std::uint64_t end = static_cast<std::uint64_t>(rva) + required;
        if (end > size_of_headers || !range_ok(file_size, static_cast<std::size_t>(rva), required)) return false;
        *offset = static_cast<std::size_t>(rva);
        return true;
    }
    for (std::size_t index = 0; index < section_count; ++index) {
        const auto& section = sections[index];
        const std::uint64_t start = section.virtual_address;
        const std::uint64_t span = std::max(section.virtual_size, section.raw_size);
        const std::uint64_t requested = rva;
        if (requested < start || requested >= start + span) continue;
        const std::uint64_t delta = requested - start;
        if (delta + required > section.raw_size) return false;
        const std::uint64_t file_offset = static_cast<std::uint64_t>(section.raw_offset) + delta;
        if (file_offset > file_size || required > file_size - file_offset) return false;
        *offset = static_cast<std::size_t>(file_offset);
        return true;
    }
    return false;
}

bool read_c_string(const std::uint8_t* bytes, std::size_t size, std::size_t offset,
                   std::size_t max_length, bool* get_data, bool* get_level) noexcept {
    if (bytes == nullptr || get_data == nullptr || get_level == nullptr || offset >= size || max_length == 0) return false;
    const std::size_t available = std::min(max_length, size - offset);
    std::size_t length = 0;
    while (length < available && bytes[offset + length] != 0) ++length;
    if (length == available) return false;
    static constexpr char kGetTheDataStub[] = "GetTheDataStub";
    static constexpr char kGetLevelStub[] = "GetLevelStub";
    const auto equals = [&](const char* text, std::size_t text_length) noexcept {
        return length == text_length && std::memcmp(bytes + offset, text, text_length) == 0;
    };
    if (equals(kGetTheDataStub, sizeof(kGetTheDataStub) - 1)) *get_data = true;
    if (equals(kGetLevelStub, sizeof(kGetLevelStub) - 1)) *get_level = true;
    return true;
}

}  // namespace

SanHeaderProbe inspect_san_header(const std::uint8_t* bytes, std::size_t size) noexcept {
    SanHeaderProbe result;
    result.input_size = size;
    if (bytes == nullptr || size < 12) {
        result.status = SanProbeStatus::truncated;
        return result;
    }
    if (std::memcmp(bytes, "ANIM", 4) != 0 || std::memcmp(bytes + 8, "AHDR", 4) != 0) {
        result.status = SanProbeStatus::not_smush_anim;
        return result;
    }
    result.status = SanProbeStatus::recognized_smush_anim;
    return result;
}

DataModuleProbe inspect_data_module_pe32(const std::uint8_t* bytes, std::size_t size) noexcept {
    DataModuleProbe result;
    if (bytes == nullptr || size < 0x40) {
        result.status = PeProbeStatus::truncated;
        return result;
    }
    if (bytes[0] != "M"[0] || bytes[1] != "Z"[0]) {
        result.status = PeProbeStatus::not_pe;
        return result;
    }
    std::uint32_t pe_offset = 0;
    if (!read_u32(bytes, size, 0x3c, &pe_offset) || !range_ok(size, pe_offset, 24) ||
        std::memcmp(bytes + pe_offset, "PE\0\0", 4) != 0) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    std::uint16_t section_count = 0;
    std::uint16_t optional_size = 0;
    if (!read_u16(bytes, size, pe_offset + 4, &result.machine) ||
        !read_u32(bytes, size, pe_offset + 8, &result.timestamp) ||
        !read_u16(bytes, size, pe_offset + 6, &section_count) ||
        !read_u16(bytes, size, pe_offset + 20, &optional_size)) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    if (result.machine != 0x014c || section_count == 0 || section_count > 96) {
        result.status = PeProbeStatus::unsupported_format;
        return result;
    }
    const std::size_t optional = static_cast<std::size_t>(pe_offset) + 24;
    if (optional_size < 104 || !range_ok(size, optional, optional_size)) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    std::uint16_t magic = 0;
    std::uint32_t size_of_headers = 0;
    std::uint32_t directory_count = 0;
    std::uint32_t export_rva = 0;
    std::uint32_t export_size = 0;
    if (!read_u16(bytes, size, optional, &magic) || magic != 0x010b ||
        !read_u32(bytes, size, optional + 60, &size_of_headers) ||
        !read_u32(bytes, size, optional + 92, &directory_count) || directory_count == 0 ||
        !read_u32(bytes, size, optional + 96, &export_rva) ||
        !read_u32(bytes, size, optional + 100, &export_size)) {
        result.status = PeProbeStatus::unsupported_format;
        return result;
    }
    const std::uint64_t section_table = static_cast<std::uint64_t>(optional) + optional_size;
    const std::uint64_t section_bytes = static_cast<std::uint64_t>(section_count) * 40U;
    if (section_table > size || section_bytes > size - section_table) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    std::array<Section, 96> sections{};
    for (std::size_t index = 0; index < section_count; ++index) {
        const std::size_t base = static_cast<std::size_t>(section_table + index * 40U);
        if (!read_u32(bytes, size, base + 8, &sections[index].virtual_size) ||
            !read_u32(bytes, size, base + 12, &sections[index].virtual_address) ||
            !read_u32(bytes, size, base + 16, &sections[index].raw_size) ||
            !read_u32(bytes, size, base + 20, &sections[index].raw_offset)) {
            result.status = PeProbeStatus::malformed;
            return result;
        }
    }
    if (export_rva == 0 || export_size == 0) {
        result.status = PeProbeStatus::valid_no_named_exports;
        return result;
    }
    if (export_size < 40) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    std::size_t export_offset = 0;
    if (!rva_to_file_offset(export_rva, 40, size_of_headers, sections.data(), section_count, size, &export_offset)) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    std::uint32_t functions_rva = 0;
    std::uint32_t names_rva = 0;
    std::uint32_t ordinals_rva = 0;
    if (!read_u32(bytes, size, export_offset + 20, &result.export_function_count) ||
        !read_u32(bytes, size, export_offset + 24, &result.named_export_count) ||
        !read_u32(bytes, size, export_offset + 28, &functions_rva) ||
        !read_u32(bytes, size, export_offset + 32, &names_rva) ||
        !read_u32(bytes, size, export_offset + 36, &ordinals_rva) ||
        result.export_function_count > 65536 || result.named_export_count > 4096) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    if (result.export_function_count != 0) {
        std::size_t functions_offset = 0;
        const std::size_t functions_bytes = static_cast<std::size_t>(result.export_function_count) * 4U;
        if (functions_rva == 0 || !rva_to_file_offset(functions_rva, functions_bytes, size_of_headers, sections.data(), section_count, size, &functions_offset)) {
            result.status = PeProbeStatus::malformed;
            return result;
        }
    }
    if (result.named_export_count == 0) {
        result.status = PeProbeStatus::valid_no_named_exports;
        return result;
    }
    std::size_t names_offset = 0;
    std::size_t ordinals_offset = 0;
    const std::size_t names_bytes = static_cast<std::size_t>(result.named_export_count) * 4U;
    const std::size_t ordinals_bytes = static_cast<std::size_t>(result.named_export_count) * 2U;
    if (names_rva == 0 || ordinals_rva == 0 ||
        !rva_to_file_offset(names_rva, names_bytes, size_of_headers, sections.data(), section_count, size, &names_offset) ||
        !rva_to_file_offset(ordinals_rva, ordinals_bytes, size_of_headers, sections.data(), section_count, size, &ordinals_offset)) {
        result.status = PeProbeStatus::malformed;
        return result;
    }
    for (std::uint32_t index = 0; index < result.named_export_count; ++index) {
        std::uint32_t name_rva = 0;
        std::uint16_t ordinal = 0;
        if (!read_u32(bytes, size, names_offset + static_cast<std::size_t>(index) * 4U, &name_rva) ||
            !read_u16(bytes, size, ordinals_offset + static_cast<std::size_t>(index) * 2U, &ordinal) ||
            ordinal >= result.export_function_count) {
            result.status = PeProbeStatus::malformed;
            return result;
        }
        std::size_t name_offset = 0;
        if (!rva_to_file_offset(name_rva, 1, size_of_headers, sections.data(), section_count, size, &name_offset) ||
            !read_c_string(bytes, size, name_offset, 256, &result.has_get_the_data_stub, &result.has_get_level_stub)) {
            result.status = PeProbeStatus::malformed;
            return result;
        }
    }
    result.status = PeProbeStatus::valid_named_exports;
    return result;
}

}  // namespace oagin::sote
