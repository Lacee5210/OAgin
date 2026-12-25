#pragma once

#include "outlast/ue3/package_reader.hpp"

#include <array>
#include <cstdint>
#include <vector>

namespace outlast::ue3 {

struct EnumNativeTail {
    // Serialized UField::Next FPackageIndex. Zero is null; positive is a
    // one-based local export; negative is a one-based local import.
    std::int32_t next_field_package_index{};
    // FName base text is resolved through the package name table. The UE3
    // numeric suffix is retained independently from the base string.
    std::vector<PropertyNameValue> enumerators;
    std::uint32_t bytes_consumed{};
};

// Aggregate-only diagnostic counters for a candidate 16-byte prefix before
// a native-only UEnum TArray<FName>. No raw word values or package identities
// are retained. The matches compare each word with the corresponding
// FObjectExport metadata field; they do not assign semantics to the word.
struct UEnumPrefixWordStats {
    std::uint32_t word_index{};
    std::uint64_t null_count{};
    std::uint64_t import_count{};
    std::uint64_t export_count{};
    std::uint64_t matches_class_index_count{};
    std::uint64_t matches_super_index_count{};
    std::uint64_t matches_package_index_count{};
    std::uint64_t matches_archetype_count{};
};

struct UEnumLayoutProbe {
    std::vector<std::uint32_t> candidate_array_count_offsets;
    std::uint32_t prefix16_candidate_count{};
    std::array<UEnumPrefixWordStats, 4> prefix16_word_stats{};
};

// Diagnostic only: a candidate position is reported only when every prefix
// word resolves as a package index and the entire remaining TArray<FName>
// is exactly bounded and name-table-valid. No native-tail decoder is relaxed.
UEnumLayoutProbe probe_native_only_uenum_layout(
    const std::vector<std::uint8_t>& native_payload,
    const std::vector<NameEntry>& names,
    const PackageSummary& summary,
    const ExportEntry& export_entry);


// Decodes the post-None native tail of a UEnum export for the measured
// Outlast UE3 860/2 and 868/3 dialects. Those versions are newer than UE3
// version 756, where UField::SuperField moved to UStruct; the tail therefore
// starts with UField::Next followed by TArray<FName> Names.
// Unknown/trailing native fields are rejected, not skipped.
EnumNativeTail decode_uenum_native_tail(
    const std::vector<std::uint8_t>& native_tail,
    const std::vector<NameEntry>& names,
    const PackageSummary& summary);

enum class ByteEnumResolutionStatus : std::uint8_t {
    Resolved,
    MissingDeclaration,
    AmbiguousDeclaration,
    ValueOutOfRange
};

struct EnumDeclaration {
    // Physical package/export identity, not merely a display name.
    std::string package_id;
    std::uint32_t export_index{};
    std::string object_name;
    std::int32_t object_name_number{};
    std::vector<PropertyNameValue> enumerators;
};

struct ByteEnumResolution {
    ByteEnumResolutionStatus status{ByteEnumResolutionStatus::MissingDeclaration};
    std::string enum_package_id;
    std::uint32_t enum_export_index{};
    std::uint8_t value{};
    PropertyNameValue enumerator;
};

// Resolves a named ByteProperty against an explicit set of decoded UEnum
// declarations. FName comparisons are ASCII case-insensitive and preserve
// the numeric suffix. Repeated copies of the same physical declaration are
// deduplicated; multiple distinct matches are ambiguous, never guessed.
// The ByteProperty byte is interpreted as the zero-based UEnum Names index.
ByteEnumResolution resolve_byte_enum_value(
    const PropertyByteEnumValue& value,
    const std::vector<EnumDeclaration>& declarations);

}  // namespace outlast::ue3
