#pragma once

#include "outlast/ue3/package_reader.hpp"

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

// Decodes the post-None native tail of a UEnum export for the measured
// Outlast UE3 860/2 and 868/3 dialects. Those versions are newer than UE3
// version 756, where UField::SuperField moved to UStruct; the tail therefore
// starts with UField::Next followed by TArray<FName> Names.
// Unknown/trailing native fields are rejected, not skipped.
EnumNativeTail decode_uenum_native_tail(
    const std::vector<std::uint8_t>& native_tail,
    const std::vector<NameEntry>& names,
    const PackageSummary& summary);

}  // namespace outlast::ue3
