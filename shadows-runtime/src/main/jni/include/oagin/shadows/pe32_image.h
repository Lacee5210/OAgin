#ifndef OAGIN_SHADOWS_PE32_IMAGE_H
#define OAGIN_SHADOWS_PE32_IMAGE_H

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace oagin::shadows {

class Pe32Error final : public std::runtime_error {
public:
    explicit Pe32Error(const std::string& message) : std::runtime_error(message) {}
};

struct Pe32Section {
    std::string name;
    std::uint32_t virtual_address = 0;
    std::uint32_t virtual_size = 0;
    std::uint32_t raw_data_offset = 0;
    std::uint32_t raw_data_size = 0;
    std::uint32_t characteristics = 0;
};

struct Pe32Export {
    std::string name;
    std::uint32_t ordinal = 0;
    std::uint32_t rva = 0;
    bool forwarded = false;
    bool executable = false;
};

enum class Pe32PointerEncoding : std::uint8_t {
    AbsoluteVirtualAddress,
    ImageBaseRelative
};

struct Pe32PointerCandidate {
    std::uint32_t source_rva = 0;
    std::uint32_t target_rva = 0;
    Pe32PointerEncoding encoding = Pe32PointerEncoding::AbsoluteVirtualAddress;
};

struct Pe32PointerScanResult {
    std::size_t bytes_scanned = 0;
    std::size_t absolute_candidates = 0;
    std::size_t image_base_relative_candidates = 0;
    bool truncated = false;
    std::vector<Pe32PointerCandidate> candidates;
};

class Pe32Image final {
public:
    static Pe32Image parse(std::string_view source_name,
                           const std::uint8_t* bytes,
                           std::size_t byte_count);

    std::uint16_t machine() const noexcept { return machine_; }
    std::uint32_t image_base() const noexcept { return image_base_; }
    std::uint32_t size_of_image() const noexcept { return size_of_image_; }
    std::uint32_t size_of_headers() const noexcept { return size_of_headers_; }
    const std::vector<Pe32Section>& sections() const noexcept { return sections_; }
    const std::vector<Pe32Export>& exports() const noexcept { return exports_; }

    const Pe32Export* find_export(std::string_view name) const noexcept;
    bool is_executable_rva(std::uint32_t rva) const noexcept;
    std::size_t rva_to_file_offset(std::uint32_t rva,
                                   std::size_t length = 1) const;

    // Scans only readable, non-executable, file-backed sections. Returned RVAs
    // are candidates for further inspection, not proof of semantic pointer fields.
    Pe32PointerScanResult scan_readable_data_pointers(
        std::size_t maximum_scan_bytes = 16u * 1024u * 1024u,
        std::size_t maximum_candidates = 65536u) const;

private:
    std::uint16_t machine_ = 0;
    std::uint32_t image_base_ = 0;
    std::uint32_t size_of_image_ = 0;
    std::uint32_t size_of_headers_ = 0;
    std::uint32_t export_rva_ = 0;
    std::uint32_t export_size_ = 0;
    const std::uint8_t* bytes_ = nullptr;
    std::size_t byte_count_ = 0;
    std::vector<Pe32Section> sections_;
    std::vector<Pe32Export> exports_;
};

struct DataModuleInfo {
    std::uint8_t module_index = 0;
    std::uint32_t image_base = 0;
    std::uint32_t size_of_image = 0;
    std::size_t named_export_count = 0;
    std::uint32_t get_the_data_stub_rva = 0;
    std::uint32_t get_level_stub_rva = 0;
};

// Parses one user-supplied DATA00.DLL ... DATA31.DLL as inert PE32 data.
// This function never maps, loads or executes Windows code.
DataModuleInfo inspect_data_module(std::string_view filename,
                                   const std::uint8_t* bytes,
                                   std::size_t byte_count);

}  // namespace oagin::shadows

#endif  // OAGIN_SHADOWS_PE32_IMAGE_H
