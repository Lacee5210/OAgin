#include "outlast/ue3/enum_reflection.hpp"

#include "outlast/ue3/object_graph.hpp"

#include <cstring>
#include <limits>
#include <string>

namespace outlast::ue3 {
namespace {

constexpr std::uint32_t kMaxEnumNames = 65'536u;
constexpr std::size_t kMaxEnumTailBytes = 1u * 1024u * 1024u;

std::int32_t read_i32(const std::vector<std::uint8_t>& bytes,
                      std::size_t offset,
                      const char* field) {
    if (offset > bytes.size() || bytes.size() - offset < 4u) {
        throw PackageError(std::string("UEnum native tail is truncated at ") + field + ".");
    }
    const std::uint32_t bits =
        static_cast<std::uint32_t>(bytes[offset]) |
        (static_cast<std::uint32_t>(bytes[offset + 1u]) << 8u) |
        (static_cast<std::uint32_t>(bytes[offset + 2u]) << 16u) |
        (static_cast<std::uint32_t>(bytes[offset + 3u]) << 24u);
    std::int32_t value{};
    static_assert(sizeof(value) == sizeof(bits),
                  "UEnum native references require 32-bit integers.");
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

}  // namespace

EnumNativeTail decode_uenum_native_tail(
    const std::vector<std::uint8_t>& native_tail,
    const std::vector<NameEntry>& names,
    const PackageSummary& summary) {
    const bool measured_dialect =
        (summary.file_version == 860u && summary.licensee_version == 2u) ||
        (summary.file_version == 868u && summary.licensee_version == 3u);
    if (!measured_dialect) {
        throw PackageError(
            "UEnum native-tail decoding is restricted to measured Outlast 860/2 and 868/3 packages.");
    }
    // UE3 VER_MOVED_SUPERFIELD_TO_USTRUCT = 756. Older archives serialize an
    // additional compatibility reference in UField::Serialize and are not
    // interpreted by this decoder.
    if (summary.file_version < 756u) {
        throw PackageError(
            "UEnum native-tail decoding does not support pre-756 UField layouts.");
    }
    if (summary.name_count != names.size()) {
        throw PackageError(
            "UEnum native-tail decoding requires the complete package name table.");
    }
    if (native_tail.size() < 8u || native_tail.size() > kMaxEnumTailBytes) {
        throw PackageError(
            "UEnum native tail is shorter than its fixed header or exceeds the size limit.");
    }

    EnumNativeTail result;
    result.next_field_package_index = read_i32(
        native_tail, 0u, "UField.Next");
    (void)resolve_package_index(
        result.next_field_package_index,
        summary.import_count,
        summary.export_count);

    const auto name_count_signed = read_i32(native_tail, 4u, "Names.ArrayNum");
    if (name_count_signed < 0 ||
        static_cast<std::uint32_t>(name_count_signed) > kMaxEnumNames) {
        throw PackageError(
            "UEnum Names array count is negative or exceeds the configured limit.");
    }

    const auto name_count = static_cast<std::uint32_t>(name_count_signed);
    const auto array_bytes = static_cast<std::uint64_t>(name_count) * 8u;
    const auto remaining = static_cast<std::uint64_t>(native_tail.size() - 8u);
    if (array_bytes != remaining) {
        throw PackageError(
            array_bytes > remaining
                ? "UEnum Names array is truncated."
                : "UEnum native tail contains unknown trailing bytes.");
    }

    result.enumerators.reserve(name_count);
    std::size_t cursor = 8u;
    for (std::uint32_t index = 0u; index < name_count; ++index) {
        const auto name_index_signed = read_i32(
            native_tail, cursor, "Names.FName.Index");
        const auto number = read_i32(
            native_tail, cursor + 4u, "Names.FName.Number");
        cursor += 8u;

        if (name_index_signed < 0 ||
            static_cast<std::uint32_t>(name_index_signed) >= summary.name_count ||
            number < 0) {
            throw PackageError(
                "UEnum Names array contains an invalid serialized FName.");
        }

        const auto name_index = static_cast<std::uint32_t>(name_index_signed);
        const auto& name_entry = names[name_index];
        if (name_entry.index != name_index) {
            throw PackageError(
                "UEnum Names array references a misaligned package name table.");
        }
        result.enumerators.push_back(PropertyNameValue{
            name_index, number, name_entry.value});
    }

    if (cursor != native_tail.size() ||
        cursor > std::numeric_limits<std::uint32_t>::max()) {
        throw PackageError(
            "UEnum native-tail byte accounting invariant failed.");
    }
    result.bytes_consumed = static_cast<std::uint32_t>(cursor);
    return result;
}

}  // namespace outlast::ue3
