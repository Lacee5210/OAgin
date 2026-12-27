#include "oagin/shadows/pe32_image.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <limits>
#include <set>
#include <sstream>
#include <utility>

namespace oagin::shadows {
namespace {

constexpr std::uint16_t kMachineI386 = 0x014c;
constexpr std::uint16_t kPe32Magic = 0x010b;
constexpr std::uint32_t kImageScnMemExecute = 0x20000000u;
constexpr std::uint32_t kImageScnMemRead = 0x40000000u;
constexpr std::size_t kDosHeaderMinimum = 64;
constexpr std::size_t kFileHeaderSize = 20;
constexpr std::size_t kSectionHeaderSize = 40;
constexpr std::size_t kOptionalHeaderMinimum = 104;
constexpr std::size_t kExportDirectorySize = 40;
constexpr std::uint32_t kMaximumSections = 96;
constexpr std::uint32_t kMaximumExportRows = 65536;
constexpr std::size_t kMaximumExportNameLength = 256;

[[noreturn]] void fail(const std::string& message) {
    throw Pe32Error(message);
}

bool range_fits(std::size_t total, std::size_t offset, std::size_t length) noexcept {
    return offset <= total && length <= total - offset;
}

std::uint16_t read_u16(const std::uint8_t* bytes, std::size_t size, std::size_t offset) {
    if (!range_fits(size, offset, 2)) fail("Truncated PE32 16-bit field.");
    return static_cast<std::uint16_t>(bytes[offset]) |
           static_cast<std::uint16_t>(static_cast<std::uint16_t>(bytes[offset + 1]) << 8);
}

std::uint32_t read_u32(const std::uint8_t* bytes, std::size_t size, std::size_t offset) {
    if (!range_fits(size, offset, 4)) fail("Truncated PE32 32-bit field.");
    return static_cast<std::uint32_t>(bytes[offset]) |
           (static_cast<std::uint32_t>(bytes[offset + 1]) << 8) |
           (static_cast<std::uint32_t>(bytes[offset + 2]) << 16) |
           (static_cast<std::uint32_t>(bytes[offset + 3]) << 24);
}

std::string read_ascii_name(const std::uint8_t* bytes,
                            std::size_t size,
                            std::size_t offset,
                            std::size_t maximum_length) {
    std::string result;
    result.reserve(std::min(maximum_length, static_cast<std::size_t>(32)));
    for (std::size_t index = 0; index < maximum_length; ++index) {
        if (!range_fits(size, offset, index + 1)) fail("Export name leaves the PE32 file.");
        const std::uint8_t value = bytes[offset + index];
        if (value == 0) {
            if (result.empty()) fail("PE32 export name is empty.");
            return result;
        }
        if (value < 0x20 || value > 0x7e) fail("PE32 export name is not printable ASCII.");
        result.push_back(static_cast<char>(value));
    }
    fail("PE32 export name is not NUL-terminated within the safety limit.");
}

std::string section_name(const std::uint8_t* bytes, std::size_t size, std::size_t offset) {
    if (!range_fits(size, offset, 8)) fail("Truncated PE32 section name.");
    std::string name;
    for (std::size_t index = 0; index < 8 && bytes[offset + index] != 0; ++index) {
        const std::uint8_t value = bytes[offset + index];
        if (value < 0x20 || value > 0x7e) fail("PE32 section name is not printable ASCII.");
        name.push_back(static_cast<char>(value));
    }
    return name;
}

std::string_view basename(std::string_view path) noexcept {
    const std::size_t separator = path.find_last_of("/\\");
    return separator == std::string_view::npos ? path : path.substr(separator + 1);
}

bool ascii_equal_ignore_case(std::string_view left, std::string_view right) noexcept {
    if (left.size() != right.size()) return false;
    for (std::size_t index = 0; index < left.size(); ++index) {
        const auto a = static_cast<unsigned char>(left[index]);
        const auto b = static_cast<unsigned char>(right[index]);
        if (std::tolower(a) != std::tolower(b)) return false;
    }
    return true;
}

std::uint8_t data_module_index(std::string_view filename) {
    const std::string_view name = basename(filename);
    if (name.size() != 10 || !ascii_equal_ignore_case(name.substr(0, 4), "DATA") ||
        !ascii_equal_ignore_case(name.substr(6, 4), ".DLL") ||
        name[4] < '0' || name[4] > '9' || name[5] < '0' || name[5] > '9') {
        fail("Expected a DATA00.DLL through DATA31.DLL module filename.");
    }
    const unsigned index = static_cast<unsigned>(name[4] - '0') * 10u +
                           static_cast<unsigned>(name[5] - '0');
    if (index > 31u) fail("DATA module index is outside the supported DATA00-DATA31 range.");
    return static_cast<std::uint8_t>(index);
}

}  // namespace

Pe32Image Pe32Image::parse(std::string_view source_name,
                           const std::uint8_t* bytes,
                           std::size_t byte_count) {
    if (bytes == nullptr || byte_count < kDosHeaderMinimum) {
        fail("PE32 input is null or shorter than a DOS header.");
    }
    if (bytes[0] != 'M' || bytes[1] != 'Z') fail("Missing DOS MZ signature.");

    const std::uint32_t nt_offset_u32 = read_u32(bytes, byte_count, 0x3c);
    const std::size_t nt_offset = static_cast<std::size_t>(nt_offset_u32);
    if (nt_offset < kDosHeaderMinimum) fail("PE header overlaps the DOS header.");
    if (!range_fits(byte_count, nt_offset, 4 + kFileHeaderSize)) {
        fail("PE header offset is outside the input file.");
    }
    if (bytes[nt_offset] != 'P' || bytes[nt_offset + 1] != 'E' ||
        bytes[nt_offset + 2] != 0 || bytes[nt_offset + 3] != 0) {
        fail("Missing PE signature.");
    }

    const std::size_t file_header = nt_offset + 4;
    const std::uint16_t machine = read_u16(bytes, byte_count, file_header);
    if (machine != kMachineI386) fail("PE32 image is not an I386 executable image.");
    const std::uint16_t section_count = read_u16(bytes, byte_count, file_header + 2);
    const std::uint16_t optional_header_size = read_u16(bytes, byte_count, file_header + 16);
    if (section_count == 0 || section_count > kMaximumSections) {
        fail("PE32 section count is outside the supported range.");
    }
    if (optional_header_size < kOptionalHeaderMinimum) {
        fail("PE32 optional header is too short to contain the export directory.");
    }

    const std::size_t optional_header = file_header + kFileHeaderSize;
    if (!range_fits(byte_count, optional_header, optional_header_size)) {
        fail("PE32 optional header leaves the input file.");
    }
    if (read_u16(bytes, byte_count, optional_header) != kPe32Magic) {
        fail("PE image is not PE32 (PE32+ is not supported).");
    }

    Pe32Image image;
    image.machine_ = machine;
    image.image_base_ = read_u32(bytes, byte_count, optional_header + 28);
    image.size_of_image_ = read_u32(bytes, byte_count, optional_header + 56);
    image.size_of_headers_ = read_u32(bytes, byte_count, optional_header + 60);
    const std::uint32_t directory_count = read_u32(bytes, byte_count, optional_header + 92);
    image.export_rva_ = read_u32(bytes, byte_count, optional_header + 96);
    image.export_size_ = read_u32(bytes, byte_count, optional_header + 100);
    image.bytes_ = bytes;
    image.byte_count_ = byte_count;

    if (image.size_of_image_ == 0 || image.size_of_headers_ == 0 ||
        image.size_of_headers_ > byte_count || image.size_of_headers_ > image.size_of_image_) {
        fail("PE32 image/header sizes are invalid.");
    }
    if (directory_count == 0 || image.export_rva_ == 0 || image.export_size_ < kExportDirectorySize) {
        fail("PE32 image does not contain a complete export directory.");
    }
    if (static_cast<std::uint64_t>(image.export_rva_) + image.export_size_ > image.size_of_image_) {
        fail("PE32 export directory exceeds SizeOfImage.");
    }

    const std::size_t section_table = optional_header + optional_header_size;
    const std::size_t section_table_size = static_cast<std::size_t>(section_count) * kSectionHeaderSize;
    if (!range_fits(byte_count, section_table, section_table_size)) {
        fail("PE32 section table leaves the input file.");
    }
    if (section_table + section_table_size > image.size_of_headers_) {
        fail("PE32 SizeOfHeaders does not cover the complete section table.");
    }

    image.sections_.reserve(section_count);
    for (std::uint16_t index = 0; index < section_count; ++index) {
        const std::size_t offset = section_table + static_cast<std::size_t>(index) * kSectionHeaderSize;
        Pe32Section section;
        section.name = section_name(bytes, byte_count, offset);
        section.virtual_size = read_u32(bytes, byte_count, offset + 8);
        section.virtual_address = read_u32(bytes, byte_count, offset + 12);
        section.raw_data_size = read_u32(bytes, byte_count, offset + 16);
        section.raw_data_offset = read_u32(bytes, byte_count, offset + 20);
        section.characteristics = read_u32(bytes, byte_count, offset + 36);

        const std::uint64_t virtual_span = std::max(section.virtual_size, section.raw_data_size);
        const std::uint64_t virtual_end = static_cast<std::uint64_t>(section.virtual_address) + virtual_span;
        if (virtual_span != 0 && (section.virtual_address < image.size_of_headers_ ||
                                  section.virtual_address >= image.size_of_image_ ||
                                  virtual_end > image.size_of_image_)) {
            fail("PE32 section virtual range overlaps headers or exceeds SizeOfImage.");
        }
        if (section.raw_data_size != 0 &&
            !range_fits(byte_count, section.raw_data_offset, section.raw_data_size)) {
            fail("PE32 section raw-data range leaves the input file.");
        }
        if (section.raw_data_size != 0 && section.raw_data_offset < image.size_of_headers_) {
            fail("PE32 section raw data overlaps the declared headers.");
        }
        for (const Pe32Section& previous : image.sections_) {
            const std::uint64_t previous_span = std::max(previous.virtual_size, previous.raw_data_size);
            const std::uint64_t previous_end = static_cast<std::uint64_t>(previous.virtual_address) + previous_span;
            if (virtual_span != 0 && previous_span != 0 &&
                section.virtual_address < previous_end && previous.virtual_address < virtual_end) {
                fail("PE32 section virtual ranges overlap.");
            }
            const std::uint64_t raw_end = static_cast<std::uint64_t>(section.raw_data_offset) + section.raw_data_size;
            const std::uint64_t previous_raw_end = static_cast<std::uint64_t>(previous.raw_data_offset) + previous.raw_data_size;
            if (section.raw_data_size != 0 && previous.raw_data_size != 0 &&
                section.raw_data_offset < previous_raw_end && previous.raw_data_offset < raw_end) {
                fail("PE32 section raw-data ranges overlap.");
            }
        }
        image.sections_.push_back(std::move(section));
    }

    const std::size_t export_offset = image.rva_to_file_offset(image.export_rva_, kExportDirectorySize);
    const std::uint32_t ordinal_base = read_u32(bytes, byte_count, export_offset + 16);
    const std::uint32_t function_count = read_u32(bytes, byte_count, export_offset + 20);
    const std::uint32_t name_count = read_u32(bytes, byte_count, export_offset + 24);
    const std::uint32_t functions_rva = read_u32(bytes, byte_count, export_offset + 28);
    const std::uint32_t names_rva = read_u32(bytes, byte_count, export_offset + 32);
    const std::uint32_t ordinals_rva = read_u32(bytes, byte_count, export_offset + 36);

    if (function_count == 0 || function_count > kMaximumExportRows ||
        name_count == 0 || name_count > function_count || name_count > kMaximumExportRows) {
        fail("PE32 export table counts are empty or exceed the safety limit.");
    }
    if (functions_rva == 0 || names_rva == 0 || ordinals_rva == 0) {
        fail("PE32 export table is missing a required array.");
    }
    const std::size_t function_table = image.rva_to_file_offset(
        functions_rva, static_cast<std::size_t>(function_count) * 4u);
    const std::size_t name_table = image.rva_to_file_offset(
        names_rva, static_cast<std::size_t>(name_count) * 4u);
    const std::size_t ordinal_table = image.rva_to_file_offset(
        ordinals_rva, static_cast<std::size_t>(name_count) * 2u);

    const std::uint64_t export_end = static_cast<std::uint64_t>(image.export_rva_) + image.export_size_;
    std::set<std::string> seen_names;
    image.exports_.reserve(name_count);
    for (std::uint32_t index = 0; index < name_count; ++index) {
        const std::uint32_t name_rva = read_u32(bytes, byte_count, name_table + static_cast<std::size_t>(index) * 4u);
        const std::uint16_t ordinal_index = read_u16(bytes, byte_count, ordinal_table + static_cast<std::size_t>(index) * 2u);
        if (ordinal_index >= function_count) fail("PE32 export name ordinal is outside the function table.");
        const std::size_t name_offset = image.rva_to_file_offset(name_rva, 1);
        const std::string name = read_ascii_name(bytes, byte_count, name_offset, kMaximumExportNameLength);
        if (!seen_names.insert(name).second) fail("PE32 export table contains duplicate names.");

        const std::uint32_t function_rva = read_u32(
            bytes, byte_count, function_table + static_cast<std::size_t>(ordinal_index) * 4u);
        if (function_rva == 0 || function_rva >= image.size_of_image_) {
            fail("PE32 named export has an invalid function RVA.");
        }
        const bool forwarded = function_rva >= image.export_rva_ && function_rva < export_end;
        const bool executable = !forwarded && image.is_executable_rva(function_rva);
        if (!forwarded) {
            // A named export must point into file-backed data, even when it is not executable.
            (void)image.rva_to_file_offset(function_rva, 1);
        }
        const std::uint64_t ordinal = static_cast<std::uint64_t>(ordinal_base) + ordinal_index;
        if (ordinal > std::numeric_limits<std::uint32_t>::max()) fail("PE32 export ordinal overflows 32 bits.");
        image.exports_.push_back(Pe32Export{name, static_cast<std::uint32_t>(ordinal),
                                            function_rva, forwarded, executable});
    }

    if (image.exports_.empty()) fail("PE32 export directory contains no named exports.");
    (void)source_name;  // Kept in the API for caller-side diagnostics without storing paths.
    return image;
}

const Pe32Export* Pe32Image::find_export(std::string_view name) const noexcept {
    const auto found = std::find_if(exports_.begin(), exports_.end(), [name](const Pe32Export& item) {
        return item.name == name;
    });
    return found == exports_.end() ? nullptr : &*found;
}

bool Pe32Image::is_executable_rva(std::uint32_t rva) const noexcept {
    for (const Pe32Section& section : sections_) {
        const std::uint64_t span = std::max(section.virtual_size, section.raw_data_size);
        const std::uint64_t end = static_cast<std::uint64_t>(section.virtual_address) + span;
        if (rva >= section.virtual_address && static_cast<std::uint64_t>(rva) < end) {
            return (section.characteristics & kImageScnMemExecute) != 0;
        }
    }
    return false;
}

std::size_t Pe32Image::rva_to_file_offset(std::uint32_t rva, std::size_t length) const {
    if (length == 0) fail("PE32 RVA mapping length must be non-zero.");
    if (rva < size_of_headers_) {
        if (length > static_cast<std::size_t>(size_of_headers_ - rva) ||
            !range_fits(byte_count_, static_cast<std::size_t>(rva), length)) {
            fail("PE32 header RVA range leaves the declared headers or input file.");
        }
        return static_cast<std::size_t>(rva);
    }
    for (const Pe32Section& section : sections_) {
        const std::uint64_t delta = static_cast<std::uint64_t>(rva) - section.virtual_address;
        const std::uint64_t span = std::max(section.virtual_size, section.raw_data_size);
        if (rva < section.virtual_address || delta >= span) continue;
        if (delta > section.raw_data_size || length > section.raw_data_size - static_cast<std::size_t>(delta)) {
            fail("PE32 RVA points to virtual-only or incomplete section data.");
        }
        const std::uint64_t file_offset = static_cast<std::uint64_t>(section.raw_data_offset) + delta;
        if (file_offset > std::numeric_limits<std::size_t>::max() ||
            !range_fits(byte_count_, static_cast<std::size_t>(file_offset), length)) {
            fail("PE32 RVA mapping exceeds the input file.");
        }
        return static_cast<std::size_t>(file_offset);
    }
    fail("PE32 RVA does not belong to a file-backed header or section.");
}

Pe32PointerScanResult Pe32Image::scan_readable_data_pointers(
    std::size_t maximum_scan_bytes,
    std::size_t maximum_candidates) const {
    Pe32PointerScanResult result;
    if (maximum_scan_bytes == 0 || maximum_candidates == 0) {
        result.truncated = std::any_of(sections_.begin(), sections_.end(),
            [](const Pe32Section& section) {
                return section.raw_data_size >= sizeof(std::uint32_t) &&
                    (section.characteristics & kImageScnMemRead) != 0 &&
                    (section.characteristics & kImageScnMemExecute) == 0;
            });
        return result;
    }

    std::vector<const Pe32Section*> target_sections;
    target_sections.reserve(sections_.size());
    for (const Pe32Section& section : sections_) {
        target_sections.push_back(&section);
    }
    std::sort(target_sections.begin(), target_sections.end(),
        [](const Pe32Section* left, const Pe32Section* right) {
            return left->virtual_address < right->virtual_address;
        });

    const auto is_readable_data_target =
        [this, &target_sections](std::uint32_t target_rva) noexcept {
            if (target_rva < size_of_headers_ || target_rva >= size_of_image_) return false;
            const auto upper = std::upper_bound(
                target_sections.begin(), target_sections.end(), target_rva,
                [](std::uint32_t rva, const Pe32Section* section) {
                    return rva < section->virtual_address;
                });
            if (upper == target_sections.begin()) return false;
            const Pe32Section& section = **std::prev(upper);
            const std::uint64_t delta =
                static_cast<std::uint64_t>(target_rva) - section.virtual_address;
            if (delta >= section.raw_data_size) return false;
            return (section.characteristics & kImageScnMemRead) != 0 &&
                   (section.characteristics & kImageScnMemExecute) == 0;
        };

    for (const Pe32Section& section : sections_) {
        if ((section.characteristics & kImageScnMemRead) == 0 ||
            (section.characteristics & kImageScnMemExecute) != 0 ||
            section.raw_data_size < sizeof(std::uint32_t)) {
            continue;
        }
        if (result.bytes_scanned >= maximum_scan_bytes) {
            result.truncated = true;
            break;
        }

        const std::size_t remaining_budget = maximum_scan_bytes - result.bytes_scanned;
        const std::size_t permitted_bytes = std::min<std::size_t>(
            section.raw_data_size, remaining_budget);
        const std::size_t scan_bytes =
            permitted_bytes - (permitted_bytes % sizeof(std::uint32_t));
        std::size_t section_bytes_scanned = 0;

        for (std::size_t offset = 0;
             offset + sizeof(std::uint32_t) <= scan_bytes;
             offset += sizeof(std::uint32_t)) {
            const std::size_t file_offset =
                static_cast<std::size_t>(section.raw_data_offset) + offset;
            const std::uint32_t value = read_u32(bytes_, byte_count_, file_offset);
            section_bytes_scanned += sizeof(std::uint32_t);
            if (value == 0) continue;

            std::uint32_t target_rva = 0;
            Pe32PointerEncoding encoding =
                Pe32PointerEncoding::AbsoluteVirtualAddress;
            bool resolved = false;

            if (value >= image_base_) {
                const std::uint32_t candidate = value - image_base_;
                if (candidate < size_of_image_ && is_readable_data_target(candidate)) {
                    target_rva = candidate;
                    encoding = Pe32PointerEncoding::AbsoluteVirtualAddress;
                    resolved = true;
                }
            } else if (value < size_of_image_ && is_readable_data_target(value)) {
                target_rva = value;
                encoding = Pe32PointerEncoding::ImageBaseRelative;
                resolved = true;
            }
            if (!resolved) continue;

            const std::uint64_t source_rva =
                static_cast<std::uint64_t>(section.virtual_address) + offset;
            if (source_rva > std::numeric_limits<std::uint32_t>::max()) {
                result.truncated = true;
                break;
            }

            result.candidates.push_back(Pe32PointerCandidate{
                static_cast<std::uint32_t>(source_rva), target_rva, encoding});
            if (encoding == Pe32PointerEncoding::AbsoluteVirtualAddress) {
                result.absolute_candidates++;
            } else {
                result.image_base_relative_candidates++;
            }
            if (result.candidates.size() >= maximum_candidates) {
                result.truncated = true;
                break;
            }
        }

        result.bytes_scanned += section_bytes_scanned;
        if (result.candidates.size() >= maximum_candidates ||
            section_bytes_scanned < section.raw_data_size) {
            result.truncated = true;
            break;
        }
    }
    return result;
}

DataModuleInfo inspect_data_module(std::string_view filename,
                                   const std::uint8_t* bytes,
                                   std::size_t byte_count) {
    const std::uint8_t index = data_module_index(filename);
    const Pe32Image image = Pe32Image::parse(filename, bytes, byte_count);
    const Pe32Export* get_data = image.find_export("GetTheDataStub");
    const Pe32Export* get_level = image.find_export("GetLevelStub");
    if (get_data == nullptr || get_level == nullptr) {
        fail("DATA module does not expose both required data-loader exports.");
    }
    for (const Pe32Export* entry : {get_data, get_level}) {
        if (entry->forwarded || !entry->executable) {
            fail("DATA loader export is forwarded or does not point into executable code.");
        }
    }

    DataModuleInfo result;
    result.module_index = index;
    result.image_base = image.image_base();
    result.size_of_image = image.size_of_image();
    result.named_export_count = image.exports().size();
    result.get_the_data_stub_rva = get_data->rva;
    result.get_level_stub_rva = get_level->rva;
    return result;
}

}  // namespace oagin::shadows
