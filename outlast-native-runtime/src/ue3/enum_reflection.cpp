#include "outlast/ue3/enum_reflection.hpp"

#include <algorithm>
#include <string>
#include <vector>

namespace outlast::ue3 {
namespace {

unsigned char ascii_lower(unsigned char value) noexcept {
    if (value >= static_cast<unsigned char>('A') &&
        value <= static_cast<unsigned char>('Z')) {
        return static_cast<unsigned char>(
            value + static_cast<unsigned char>('a' - 'A'));
    }
    return value;
}

bool same_fname(const std::string& left, std::int32_t left_number,
                const std::string& right, std::int32_t right_number) {
    if (left_number != right_number || left.size() != right.size()) {
        return false;
    }
    for (std::size_t index = 0u; index < left.size(); ++index) {
        if (ascii_lower(static_cast<unsigned char>(left[index])) !=
            ascii_lower(static_cast<unsigned char>(right[index]))) {
            return false;
        }
    }
    return true;
}

bool same_declaration(const EnumDeclaration& left,
                      const EnumDeclaration& right) {
    if (left.package_id != right.package_id ||
        left.export_index != right.export_index ||
        left.object_name != right.object_name ||
        left.object_name_number != right.object_name_number ||
        left.enumerators.size() != right.enumerators.size()) {
        return false;
    }
    for (std::size_t index = 0u; index < left.enumerators.size(); ++index) {
        const auto& a = left.enumerators[index];
        const auto& b = right.enumerators[index];
        if (a.index != b.index || a.number != b.number ||
            a.resolved_name != b.resolved_name) {
            return false;
        }
    }
    return true;
}

}  // namespace

ByteEnumResolution resolve_byte_enum_value(
    const PropertyByteEnumValue& value,
    const std::vector<EnumDeclaration>& declarations) {
    ByteEnumResolution result;
    result.value = value.value;

    if (value.enum_name.empty() || value.enum_name == "None") {
        result.status = ByteEnumResolutionStatus::MissingDeclaration;
        return result;
    }
    if (value.enum_name_number < 0) {
        throw PackageError("ByteProperty contains a negative enum FName suffix.");
    }

    std::vector<const EnumDeclaration*> matches;
    for (const auto& declaration : declarations) {
        if (declaration.package_id.empty() || declaration.object_name.empty() ||
            declaration.object_name_number < 0) {
            throw PackageError("UEnum declaration has an invalid package/object identity.");
        }
        if (!same_fname(value.enum_name, value.enum_name_number,
                        declaration.object_name, declaration.object_name_number)) {
            continue;
        }

        const auto duplicate = std::find_if(
            matches.begin(), matches.end(),
            [&declaration](const EnumDeclaration* existing) {
                return existing->package_id == declaration.package_id &&
                       existing->export_index == declaration.export_index;
            });
        if (duplicate != matches.end()) {
            if (!same_declaration(**duplicate, declaration)) {
                throw PackageError(
                    "The same physical UEnum export was supplied with conflicting declarations.");
            }
            continue;
        }
        matches.push_back(&declaration);
    }

    if (matches.empty()) {
        result.status = ByteEnumResolutionStatus::MissingDeclaration;
        return result;
    }
    if (matches.size() != 1u) {
        result.status = ByteEnumResolutionStatus::AmbiguousDeclaration;
        return result;
    }

    const auto& declaration = *matches.front();
    result.enum_package_id = declaration.package_id;
    result.enum_export_index = declaration.export_index;
    if (static_cast<std::size_t>(value.value) >= declaration.enumerators.size()) {
        result.status = ByteEnumResolutionStatus::ValueOutOfRange;
        return result;
    }

    result.status = ByteEnumResolutionStatus::Resolved;
    result.enumerator = declaration.enumerators[value.value];
    return result;
}

}  // namespace outlast::ue3
