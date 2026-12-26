#include "outlast/ue3/enum_reflection.hpp"
#include "outlast/ue3/package_reader.hpp"
#include "outlast/ue3/object_graph.hpp"

#include <array>
#include <cstdint>
#include <exception>
#include <filesystem>
#include <iostream>
#include <map>
#include <new>
#include <string>
#include <variant>
#include <vector>

namespace {

using Counts = std::map<std::string, std::uint64_t>;

struct FailureSample {
    std::uint32_t export_index{};
    std::string class_name;
    std::string message;
};

struct PropertySample {
    std::uint32_t export_index{};
    std::string class_name;
    std::string property_name;
    std::string property_type;
    std::string struct_name;
    std::string enum_name;
    std::uint64_t tag_offset{};
    std::uint32_t tag_header_size{};
    std::uint64_t value_offset{};
    std::int32_t data_size{};
    std::int32_t array_index{};
};

constexpr std::size_t kMaxFailureSamples = 256u;
constexpr std::size_t kMaxPropertySamples = 4096u;

std::string json_escape(const std::string& value) {
    std::string result;
    result.reserve(value.size() + 8u);
    for (const unsigned char character : value) {
        switch (character) {
            case '"': result += "\\\""; break;
            case '\\': result += "\\\\"; break;
            case '\n': result += "\\n"; break;
            case '\r': result += "\\r"; break;
            case '\t': result += "\\t"; break;
            default:
                if (character < 0x20u) result += '?';
                else result.push_back(static_cast<char>(character));
                break;
        }
    }
    return result;
}

void print_count_map(const char* key, const Counts& counts, bool comma) {
    std::cout << "  \"" << key << "\": {";
    bool first = true;
    for (const auto& entry : counts) {
        std::cout << (first ? "\n" : ",\n")
                  << "    \"" << json_escape(entry.first) << "\": "
                  << entry.second;
        first = false;
    }
    if (!first) std::cout << "\n  ";
    std::cout << "}" << (comma ? ",\n" : "\n");
}

std::string class_name_for(
    const outlast::ue3::ExportEntry& item,
    const outlast::ue3::PackageSummary& summary,
    const std::vector<outlast::ue3::ImportEntry>& imports,
    const std::vector<outlast::ue3::ExportEntry>& exports) {
    const auto reference = outlast::ue3::resolve_package_index(
        item.class_index, summary.import_count, summary.export_count);
    if (reference.kind == outlast::ue3::PackageObjectKind::Null) return "<none>";
    if (reference.kind == outlast::ue3::PackageObjectKind::Import)
        return imports.at(reference.index).object_name;
    return exports.at(reference.index).object_name;
}


}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: outlast_payload_inspect <package.upk>\n";
        return 2;
    }

    try {
        const std::filesystem::path package_path(argv[1]);
        const outlast::ue3::PackageReader reader(package_path);
        const auto& summary = reader.summary();
        const auto names = reader.read_name_table();
        const auto imports = reader.read_import_table(names);
        const auto exports = reader.read_export_table(names);
        const auto dependencies = reader.read_dependency_table();

        // Validate package indices before using class references to label payloads.
        auto object_graph = outlast::ue3::build_package_object_graph(
            summary, imports, exports, dependencies);

        std::uint64_t exports_without_serial_data = 0u;
        std::uint64_t serial_export_count = 0u;
        std::uint64_t parsed_property_block_count = 0u;
        std::uint64_t non_empty_property_block_count = 0u;
        std::uint64_t empty_property_block_count = 0u;
        std::uint64_t failed_property_block_count = 0u;
        std::uint64_t property_count = 0u;
        std::uint64_t decoded_property_value_count = 0u;
        std::uint64_t opaque_property_value_count = 0u;
        std::uint64_t decoded_struct_property_value_count = 0u;
        std::uint64_t opaque_struct_property_value_count = 0u;
        std::uint64_t post_none_native_tail_bytes = 0u;
        std::uint64_t tagged_property_prefix_probe_attempt_count = 0u;
        std::uint64_t tagged_property_prefix_candidate_export_count = 0u;
        std::uint64_t tagged_property_prefix_ambiguous_export_count = 0u;
        std::uint64_t tagged_property_prefix_candidate_match_count = 0u;
        std::uint64_t tagged_property_prefix_candidate_property_count = 0u;
        std::uint64_t tagged_property_prefix_candidate_native_tail_bytes = 0u;
        Counts tagged_property_prefix_offset_counts;
        std::uint64_t tagged_property_prefix_enum_candidate_export_count = 0u;
        std::uint64_t tagged_property_prefix_non_enum_candidate_export_count = 0u;
        Counts tagged_property_prefix_enum_offset_counts;
        Counts tagged_property_prefix_non_enum_offset_counts;
        std::uint64_t property_offset_validated_count = 0u;
        std::uint64_t tagged_property_object_reference_count = 0u;
        std::uint64_t tagged_property_object_reference_edge_count = 0u;
        std::uint64_t tagged_property_null_reference_count = 0u;
        std::uint64_t tagged_property_class_reference_count = 0u;
        std::uint64_t tagged_property_class_reference_edge_count = 0u;
        std::uint64_t tagged_property_null_class_reference_count = 0u;
        std::uint64_t uenum_candidate_export_count = 0u;
        std::uint64_t uenum_property_block_failure_count = 0u;
        std::uint64_t uenum_native_tail_decoded_count = 0u;
        std::uint64_t uenum_native_tail_failure_count = 0u;
        std::uint64_t uenum_enumerator_name_count = 0u;
        std::uint64_t uenum_maximum_enumerator_count = 0u;
        std::uint64_t uenum_next_field_null_count = 0u;
        std::uint64_t uenum_next_field_import_count = 0u;
        std::uint64_t uenum_next_field_export_count = 0u;
        std::uint64_t uenum_native_only_payload_count = 0u;
        std::uint64_t uenum_native_only_layout_probe_payload_count = 0u;
        std::uint64_t uenum_native_only_prefix16_candidate_count = 0u;
        std::array<outlast::ue3::UEnumPrefixWordStats, 4> uenum_native_only_prefix16_word_stats{};
        for (std::size_t index = 0u; index < uenum_native_only_prefix16_word_stats.size(); ++index) {
            uenum_native_only_prefix16_word_stats[index].word_index = static_cast<std::uint32_t>(index);
        }
        Counts uenum_native_only_layout_probe_offset_counts;
        Counts uenum_native_tail_failure_messages;
        std::vector<outlast::ue3::EnumDeclaration> enum_declarations;
        std::vector<outlast::ue3::PropertyByteEnumValue> byte_enum_uses;
        std::uint64_t byte_enum_resolved_count = 0u;
        std::uint64_t byte_enum_missing_declaration_count = 0u;
        std::uint64_t byte_enum_ambiguous_declaration_count = 0u;
        std::uint64_t byte_enum_value_out_of_range_count = 0u;
        Counts serial_export_class_counts;
        Counts property_type_counts;
        Counts struct_name_counts;
        Counts class_property_type_counts;
        Counts failure_class_message_counts;
        Counts failure_message_counts;
        std::vector<FailureSample> failure_samples;
        std::vector<PropertySample> property_samples;
        failure_samples.reserve(kMaxFailureSamples);
        property_samples.reserve(kMaxPropertySamples);

        for (const auto& item : exports) {
            if (item.serial_size == 0) {
                ++exports_without_serial_data;
                continue;
            }
            if (item.serial_size < 0)
                throw outlast::ue3::PackageError("Export table contains a negative serial-data size.");

            ++serial_export_count;
            const auto class_name = class_name_for(item, summary, imports, exports);
            ++serial_export_class_counts[class_name];
            const bool is_uenum_export = class_name == "Enum";
            if (is_uenum_export) ++uenum_candidate_export_count;
            bool uenum_scan_attempted = false;
            const auto record_uenum_native_tail = [&](const std::vector<std::uint8_t>& bytes) {
                const auto enum_tail = outlast::ue3::decode_uenum_native_tail(
                    bytes, names, summary);
                enum_declarations.push_back(outlast::ue3::EnumDeclaration{
                    package_path.stem().string(), item.index,
                    item.object_name, item.object_name_number,
                    enum_tail.enumerators});
                ++uenum_native_tail_decoded_count;
                uenum_enumerator_name_count += enum_tail.enumerators.size();
                if (enum_tail.enumerators.size() > uenum_maximum_enumerator_count) {
                    uenum_maximum_enumerator_count = enum_tail.enumerators.size();
                }
                const auto next_reference = outlast::ue3::resolve_package_index(
                    enum_tail.next_field_package_index,
                    summary.import_count, summary.export_count);
                switch (next_reference.kind) {
                    case outlast::ue3::PackageObjectKind::Null:
                        ++uenum_next_field_null_count;
                        break;
                    case outlast::ue3::PackageObjectKind::Import:
                        ++uenum_next_field_import_count;
                        break;
                    case outlast::ue3::PackageObjectKind::Export:
                        ++uenum_next_field_export_count;
                        break;
                }
            };

            try {
                outlast::ue3::TaggedPropertyBlock block;
                try {
                    block = reader.read_tagged_properties(item, names);
                } catch (const std::bad_alloc&) {
                    throw;
                } catch (const std::exception&) {
                    // Diagnostic only: search a bounded aligned prefix region for
                    // a complete, otherwise-valid tagged-property stream. The
                    // default parser remains strict and the candidate is not used.
                    ++tagged_property_prefix_probe_attempt_count;
                    const auto prefix_candidates =
                        reader.probe_tagged_property_prefixes(item, names, 64u);
                    if (!prefix_candidates.empty()) {
                        ++tagged_property_prefix_candidate_export_count;
                        if (is_uenum_export) {
                            ++tagged_property_prefix_enum_candidate_export_count;
                        } else {
                            ++tagged_property_prefix_non_enum_candidate_export_count;
                        }
                        if (prefix_candidates.size() > 1u) {
                            ++tagged_property_prefix_ambiguous_export_count;
                        }
                        tagged_property_prefix_candidate_match_count +=
                            prefix_candidates.size();
                        for (const auto& candidate : prefix_candidates) {
                            const auto offset_key = std::to_string(candidate.prefix_bytes);
                            ++tagged_property_prefix_offset_counts[offset_key];
                            if (is_uenum_export) {
                                ++tagged_property_prefix_enum_offset_counts[offset_key];
                            } else {
                                ++tagged_property_prefix_non_enum_offset_counts[offset_key];
                            }
                            tagged_property_prefix_candidate_property_count +=
                                candidate.property_count;
                            tagged_property_prefix_candidate_native_tail_bytes +=
                                candidate.trailing_native_bytes;
                        }
                    }
                    // Some real UEnum exports have no tagged-property prefix:
                    // their serial stream begins directly with UField::Next and
                    // TArray<FName>. Accept that representation only when the
                    // bounded decoder consumes the entire raw serial payload.
                    if (!is_uenum_export) throw;
                    uenum_scan_attempted = true;
                    try {
                        if (item.serial_offset < 0 || item.serial_size <= 0) {
                            throw outlast::ue3::PackageError(
                                "Native-only UEnum export has an invalid serial range.");
                        }
                        const auto native_only_payload = reader.read_at(
                            static_cast<std::uint64_t>(item.serial_offset),
                            static_cast<std::size_t>(item.serial_size));
                        const auto layout_probe =
                            outlast::ue3::probe_native_only_uenum_layout(
                                native_only_payload, names, summary, item);
                        if (!layout_probe.candidate_array_count_offsets.empty()) {
                            ++uenum_native_only_layout_probe_payload_count;
                            for (const auto offset : layout_probe.candidate_array_count_offsets) {
                                ++uenum_native_only_layout_probe_offset_counts[
                                    std::to_string(offset)];
                            }
                        }
                        if (layout_probe.prefix16_candidate_count > 1u) {
                            throw outlast::ue3::PackageError(
                                "UEnum layout probe returned more than one 16-byte prefix candidate.");
                        }
                        if (layout_probe.prefix16_candidate_count == 1u) {
                            ++uenum_native_only_prefix16_candidate_count;
                            for (std::size_t index = 0u;
                                 index < uenum_native_only_prefix16_word_stats.size(); ++index) {
                                auto& total = uenum_native_only_prefix16_word_stats[index];
                                const auto& sample = layout_probe.prefix16_word_stats[index];
                                total.null_count += sample.null_count;
                                total.import_count += sample.import_count;
                                total.export_count += sample.export_count;
                                total.matches_class_index_count += sample.matches_class_index_count;
                                total.matches_super_index_count += sample.matches_super_index_count;
                                total.matches_package_index_count += sample.matches_package_index_count;
                                total.matches_archetype_count += sample.matches_archetype_count;
                            }
                        }
                        record_uenum_native_tail(native_only_payload);
                        ++uenum_native_only_payload_count;
                        ++parsed_property_block_count;
                        ++empty_property_block_count;
                        continue;
                    } catch (const std::bad_alloc&) {
                        throw;
                    } catch (const std::exception& error) {
                        ++uenum_native_tail_failure_count;
                        ++uenum_native_tail_failure_messages[error.what()];
                        throw;
                    }
                }
                ++parsed_property_block_count;
                post_none_native_tail_bytes += block.trailing_native_bytes.size();
                if (block.properties.empty()) ++empty_property_block_count;
                else ++non_empty_property_block_count;

                const auto serial_end = block.serial_offset + block.serial_size;
                for (const auto& property : block.properties) {
                    if (property.tag_offset < block.serial_offset ||
                        property.value_offset < property.tag_offset ||
                        property.value_offset != property.tag_offset + property.tag_header_size ||
                        property.value_offset > serial_end ||
                        property.data_size < 0 ||
                        static_cast<std::uint64_t>(property.data_size) >
                            serial_end - property.value_offset) {
                        throw outlast::ue3::PackageError(
                            "Tagged-property source offsets exceed their export serial range.");
                    }

                    ++property_count;
                    ++property_offset_validated_count;
                    ++property_type_counts[property.type];
                    ++class_property_type_counts[class_name + " :: " + property.type];
                    if (property_samples.size() < kMaxPropertySamples) {
                        property_samples.push_back(PropertySample{
                            item.index,
                            class_name,
                            property.name,
                            property.type,
                            property.struct_name,
                            property.enum_name,
                            property.tag_offset,
                            property.tag_header_size,
                            property.value_offset,
                            property.data_size,
                            property.array_index
                        });
                    }
                    if (const auto* byte_enum =
                            std::get_if<outlast::ue3::PropertyByteEnumValue>(
                                &property.decoded_value)) {
                        byte_enum_uses.push_back(*byte_enum);
                    }
                    const bool opaque_value =
                        std::holds_alternative<std::monostate>(property.decoded_value);
                    if (opaque_value) ++opaque_property_value_count;
                    else ++decoded_property_value_count;
                    if (property.type == "StructProperty") {
                        ++struct_name_counts[property.struct_name];
                        if (opaque_value) ++opaque_struct_property_value_count;
                        else ++decoded_struct_property_value_count;
                    }
                }

                const auto reference_stats =
                    outlast::ue3::append_tagged_property_reference_edges(
                        object_graph, item.index, block,
                        summary.import_count, summary.export_count);
                tagged_property_object_reference_count +=
                    reference_stats.total_reference_count;
                tagged_property_object_reference_edge_count +=
                    reference_stats.non_null_reference_count;
                tagged_property_null_reference_count +=
                    reference_stats.null_reference_count;
                tagged_property_class_reference_count +=
                    reference_stats.total_class_reference_count;
                tagged_property_class_reference_edge_count +=
                    reference_stats.non_null_class_reference_count;
                tagged_property_null_class_reference_count +=
                    reference_stats.null_class_reference_count;

                if (is_uenum_export) {
                    uenum_scan_attempted = true;
                    try {
                        record_uenum_native_tail(block.trailing_native_bytes);
                    } catch (const std::bad_alloc&) {
                        throw;
                    } catch (const std::exception& error) {
                        ++uenum_native_tail_failure_count;
                        ++uenum_native_tail_failure_messages[error.what()];
                    }
                }
            } catch (const std::bad_alloc&) {
                // A host memory failure is not an unsupported export. Stop the
                // scan so the private runner does not continue under memory pressure.
                throw;
            } catch (const std::exception& error) {
                // One unsupported/native export must not hide valid streams elsewhere.
                // Full parser-error details remain only in the private runner report.
                if (is_uenum_export && !uenum_scan_attempted) {
                    ++uenum_property_block_failure_count;
                }
                ++failed_property_block_count;
                ++failure_message_counts[error.what()];
                ++failure_class_message_counts[class_name + " :: " + error.what()];
                if (failure_samples.size() < kMaxFailureSamples) {
                    failure_samples.push_back(FailureSample{
                        item.index, class_name, error.what()
                    });
                }
            }
        }

        for (const auto& byte_enum : byte_enum_uses) {
            const auto resolution =
                outlast::ue3::resolve_byte_enum_value(byte_enum, enum_declarations);
            switch (resolution.status) {
                case outlast::ue3::ByteEnumResolutionStatus::Resolved:
                    ++byte_enum_resolved_count;
                    break;
                case outlast::ue3::ByteEnumResolutionStatus::MissingDeclaration:
                    ++byte_enum_missing_declaration_count;
                    break;
                case outlast::ue3::ByteEnumResolutionStatus::AmbiguousDeclaration:
                    ++byte_enum_ambiguous_declaration_count;
                    break;
                case outlast::ue3::ByteEnumResolutionStatus::ValueOutOfRange:
                    ++byte_enum_value_out_of_range_count;
                    break;
            }
        }

        const auto struct_type_entry = property_type_counts.find("StructProperty");
        const std::uint64_t struct_property_type_count =
            struct_type_entry == property_type_counts.end() ? 0u : struct_type_entry->second;
        std::uint64_t struct_name_count = 0u;
        for (const auto& entry : struct_name_counts) struct_name_count += entry.second;

        std::uint64_t tagged_property_prefix_enum_match_count = 0u;
        std::uint64_t tagged_property_prefix_non_enum_match_count = 0u;
        for (const auto& entry : tagged_property_prefix_enum_offset_counts) {
            tagged_property_prefix_enum_match_count += entry.second;
        }
        for (const auto& entry : tagged_property_prefix_non_enum_offset_counts) {
            tagged_property_prefix_non_enum_match_count += entry.second;
        }

        if (tagged_property_prefix_enum_match_count +
                tagged_property_prefix_non_enum_match_count !=
            tagged_property_prefix_candidate_match_count) {
            throw outlast::ue3::PackageError(
                "Tagged-property prefix class-category histograms failed accounting.");
        }

        if (exports_without_serial_data + serial_export_count != exports.size() ||
            parsed_property_block_count + failed_property_block_count != serial_export_count ||
            non_empty_property_block_count + empty_property_block_count != parsed_property_block_count ||
            decoded_property_value_count + opaque_property_value_count != property_count ||
            decoded_struct_property_value_count + opaque_struct_property_value_count !=
                struct_property_type_count ||
            struct_name_count != struct_property_type_count ||
            property_offset_validated_count != property_count ||
            tagged_property_object_reference_edge_count +
                    tagged_property_null_reference_count !=
                tagged_property_object_reference_count ||
            tagged_property_class_reference_edge_count +
                    tagged_property_null_class_reference_count !=
                tagged_property_class_reference_count ||
            uenum_candidate_export_count !=
                uenum_property_block_failure_count +
                uenum_native_tail_decoded_count +
                uenum_native_tail_failure_count ||
            uenum_native_tail_decoded_count !=
                uenum_next_field_null_count +
                uenum_next_field_import_count +
                uenum_next_field_export_count ||
            uenum_maximum_enumerator_count > uenum_enumerator_name_count ||
            uenum_native_only_prefix16_candidate_count > uenum_native_only_layout_probe_payload_count ||
            tagged_property_prefix_candidate_export_count >
                tagged_property_prefix_probe_attempt_count ||
            tagged_property_prefix_ambiguous_export_count >
                tagged_property_prefix_candidate_export_count ||
            tagged_property_prefix_candidate_match_count <
                tagged_property_prefix_candidate_export_count ||
            tagged_property_prefix_candidate_export_count !=
                tagged_property_prefix_enum_candidate_export_count +
                tagged_property_prefix_non_enum_candidate_export_count ||
            byte_enum_uses.size() != byte_enum_resolved_count +
                byte_enum_missing_declaration_count +
                byte_enum_ambiguous_declaration_count +
                byte_enum_value_out_of_range_count) {
            throw outlast::ue3::PackageError(
                "Payload inspection counters failed their accounting invariants.");
        }

        for (std::size_t index = 0u; index < uenum_native_only_prefix16_word_stats.size(); ++index) {
            const auto& stats = uenum_native_only_prefix16_word_stats[index];
            if (stats.word_index != index ||
                stats.null_count + stats.import_count + stats.export_count !=
                    uenum_native_only_prefix16_candidate_count ||
                stats.matches_class_index_count > uenum_native_only_prefix16_candidate_count ||
                stats.matches_super_index_count > uenum_native_only_prefix16_candidate_count ||
                stats.matches_package_index_count > uenum_native_only_prefix16_candidate_count ||
                stats.matches_archetype_count > uenum_native_only_prefix16_candidate_count) {
                throw outlast::ue3::PackageError(
                    "UEnum prefix-word diagnostic counters failed their accounting invariants.");
            }
        }

        std::cout << "{\n"
                  << "  \"packageFile\": \"" << json_escape(package_path.filename().string()) << "\",\n"
                  << "  \"fileVersion\": " << summary.file_version << ",\n"
                  << "  \"licenseeVersion\": " << summary.licensee_version << ",\n"
                  << "  \"exportCount\": " << exports.size() << ",\n"
                  << "  \"exportsWithoutSerialData\": " << exports_without_serial_data << ",\n"
                  << "  \"serialExportCount\": " << serial_export_count << ",\n"
                  << "  \"parsedPropertyBlockCount\": " << parsed_property_block_count << ",\n"
                  << "  \"nonEmptyPropertyBlockCount\": " << non_empty_property_block_count << ",\n"
                  << "  \"emptyPropertyBlockCount\": " << empty_property_block_count << ",\n"
                  << "  \"failedPropertyBlockCount\": " << failed_property_block_count << ",\n"
                  << "  \"propertyCount\": " << property_count << ",\n"
                  << "  \"decodedPropertyValueCount\": " << decoded_property_value_count << ",\n"
                  << "  \"opaquePropertyValueCount\": " << opaque_property_value_count << ",\n"
                  << "  \"decodedStructPropertyValueCount\": "
                  << decoded_struct_property_value_count << ",\n"
                  << "  \"opaqueStructPropertyValueCount\": "
                  << opaque_struct_property_value_count << ",\n"
                  << "  \"postNoneNativeTailBytes\": " << post_none_native_tail_bytes << ",\n"
                  << "  \"propertyOffsetValidatedCount\": " << property_offset_validated_count << ",\n"
                  << "  \"taggedPropertyObjectReferenceCount\": "
                  << tagged_property_object_reference_count << ",\n"
                  << "  \"taggedPropertyObjectReferenceEdgeCount\": "
                  << tagged_property_object_reference_edge_count << ",\n"
                  << "  \"taggedPropertyNullReferenceCount\": "
                  << tagged_property_null_reference_count << ",\n"
                  << "  \"taggedPropertyClassReferenceCount\": "
                  << tagged_property_class_reference_count << ",\n"
                  << "  \"taggedPropertyClassReferenceEdgeCount\": "
                  << tagged_property_class_reference_edge_count << ",\n"
                  << "  \"taggedPropertyNullClassReferenceCount\": "
                  << tagged_property_null_class_reference_count << ",\n"
                  << "  \"taggedPropertyPrefixProbe\": {\n"
                   << "    \"attemptedExportCount\": " << tagged_property_prefix_probe_attempt_count << ",\n"
                   << "    \"candidateExportCount\": " << tagged_property_prefix_candidate_export_count << ",\n"
                   << "    \"ambiguousExportCount\": " << tagged_property_prefix_ambiguous_export_count << ",\n"
                   << "    \"candidateMatchCount\": " << tagged_property_prefix_candidate_match_count << ",\n"
                   << "    \"candidatePropertyCount\": " << tagged_property_prefix_candidate_property_count << ",\n"
                   << "    \"candidateNativeTailBytes\": " << tagged_property_prefix_candidate_native_tail_bytes << ",\n"
                   << "    \"directEnumCandidateExportCount\": " << tagged_property_prefix_enum_candidate_export_count << ",\n"
                   << "    \"nonEnumCandidateExportCount\": " << tagged_property_prefix_non_enum_candidate_export_count << ",\n"
                   << "    \"maximumPrefixBytes\": 64,\n"
                   << "    \"alignmentBytes\": 4,\n"
                   << "    \"offsetCounts\": {";
         bool first_prefix_offset = true;
         for (const auto& entry : tagged_property_prefix_offset_counts) {
             std::cout << (first_prefix_offset ? "\n" : ",\n")
                       << "      \"" << json_escape(entry.first) << "\": " << entry.second;
             first_prefix_offset = false;
         }
         if (!first_prefix_offset) std::cout << "\n    ";
         std::cout << "},\n"
                   << "    \"directEnumOffsetCounts\": {";
         bool first_enum_prefix_offset = true;
         for (const auto& entry : tagged_property_prefix_enum_offset_counts) {
             std::cout << (first_enum_prefix_offset ? "\n" : ",\n")
                       << "      \"" << json_escape(entry.first) << "\": " << entry.second;
             first_enum_prefix_offset = false;
         }
         if (!first_enum_prefix_offset) std::cout << "\n    ";
         std::cout << "},\n"
                   << "    \"nonEnumOffsetCounts\": {";
         bool first_non_enum_prefix_offset = true;
         for (const auto& entry : tagged_property_prefix_non_enum_offset_counts) {
             std::cout << (first_non_enum_prefix_offset ? "\n" : ",\n")
                       << "      \"" << json_escape(entry.first) << "\": " << entry.second;
             first_non_enum_prefix_offset = false;
         }
         if (!first_non_enum_prefix_offset) std::cout << "\n    ";
         std::cout << "}\n"
                   << "  },\n"
                   << "  \"uEnumNativeTailScan\": {\n"
                  << "    \"candidateExportCount\": " << uenum_candidate_export_count << ",\n"
                  << "    \"propertyBlockFailureCount\": " << uenum_property_block_failure_count << ",\n"
                  << "    \"nativeOnlyPayloadCount\": " << uenum_native_only_payload_count << ",\n"
                  << "    \"nativeOnlyLayoutProbePayloadCount\": " << uenum_native_only_layout_probe_payload_count << ",\n"
                  << "    \"nativeOnlyPrefix16CandidateCount\": " << uenum_native_only_prefix16_candidate_count << ",\n"
                  << "    \"nativeOnlyPrefix16WordStats\": [\n";
        for (std::size_t index = 0u; index < uenum_native_only_prefix16_word_stats.size(); ++index) {
            const auto& stats = uenum_native_only_prefix16_word_stats[index];
            std::cout << "      {\"wordIndex\": " << stats.word_index
                      << ", \"nullCount\": " << stats.null_count
                      << ", \"importCount\": " << stats.import_count
                      << ", \"exportCount\": " << stats.export_count
                      << ", \"matchesClassIndexCount\": " << stats.matches_class_index_count
                      << ", \"matchesSuperIndexCount\": " << stats.matches_super_index_count
                      << ", \"matchesPackageIndexCount\": " << stats.matches_package_index_count
                      << ", \"matchesArchetypeCount\": " << stats.matches_archetype_count
                      << "}" << (index + 1u == uenum_native_only_prefix16_word_stats.size() ? "\n" : ",\n");
        }
        std::cout << "    ],\n"
                  << "    \"decodedExportCount\": " << uenum_native_tail_decoded_count << ",\n"
                  << "    \"decodeFailureCount\": " << uenum_native_tail_failure_count << ",\n"
                  << "    \"enumeratorNameCount\": " << uenum_enumerator_name_count << ",\n"
                  << "    \"maximumEnumeratorCount\": " << uenum_maximum_enumerator_count << ",\n"
                  << "    \"nextFieldNullCount\": " << uenum_next_field_null_count << ",\n"
                  << "    \"nextFieldImportCount\": " << uenum_next_field_import_count << ",\n"
                  << "    \"nextFieldExportCount\": " << uenum_next_field_export_count << "\n"
                  << "  },\n"
                  << "  \"bytePropertyEnumResolution\": {\n"
                  << "    \"taggedValueCount\": " << byte_enum_uses.size() << ",\n"
                  << "    \"resolvedCount\": " << byte_enum_resolved_count << ",\n"
                  << "    \"missingDeclarationCount\": " << byte_enum_missing_declaration_count << ",\n"
                  << "    \"ambiguousDeclarationCount\": " << byte_enum_ambiguous_declaration_count << ",\n"
                  << "    \"valueOutOfRangeCount\": " << byte_enum_value_out_of_range_count << ",\n"
                  << "    \"resolutionScope\": \"package-local only\",\n"
                  << "    \"enumDeclarationCount\": " << enum_declarations.size() << "\n"
                  << "  },\n"
                  << "  \"propertySampleLimit\": " << kMaxPropertySamples << ",\n"
                  << "  \"propertySamplesOmitted\": " << (property_count - property_samples.size()) << ",\n"
                  << "  \"failureSampleLimit\": " << kMaxFailureSamples << ",\n"
                  << "  \"failureSamplesOmitted\": "
                  << (failed_property_block_count - failure_samples.size()) << ",\n";
        print_count_map("uEnumNativeTailFailureMessages", uenum_native_tail_failure_messages, true);
        print_count_map("nativeOnlyLayoutProbeOffsetCounts", uenum_native_only_layout_probe_offset_counts, true);
        print_count_map("serialExportClassCounts", serial_export_class_counts, true);
        print_count_map("propertyTypeCounts", property_type_counts, true);
        print_count_map("structNameCounts", struct_name_counts, true);
        print_count_map("classPropertyTypeCounts", class_property_type_counts, true);
        print_count_map("failureClassMessageCounts", failure_class_message_counts, true);
        print_count_map("failureMessageCounts", failure_message_counts, true);
        std::cout << "  \"propertySamples\": [";
        for (std::size_t index = 0u; index < property_samples.size(); ++index) {
            const auto& sample = property_samples[index];
            std::cout << (index == 0u ? "\n" : ",\n")
                      << "    {\"exportIndex\": " << sample.export_index
                      << ", \"className\": \"" << json_escape(sample.class_name)
                      << "\", \"propertyName\": \"" << json_escape(sample.property_name)
                      << "\", \"propertyType\": \"" << json_escape(sample.property_type)
                      << "\", \"structName\": \"" << json_escape(sample.struct_name)
                      << "\", \"enumName\": \"" << json_escape(sample.enum_name)
                      << "\", \"tagOffset\": " << sample.tag_offset
                      << ", \"tagHeaderSize\": " << sample.tag_header_size
                      << ", \"valueOffset\": " << sample.value_offset
                      << ", \"dataSize\": " << sample.data_size
                      << ", \"arrayIndex\": " << sample.array_index
                      << "}";
        }
        if (!property_samples.empty()) std::cout << "\n  ";
        std::cout << "],\n";
        std::cout << "  \"failureSamples\": [";
        for (std::size_t index = 0u; index < failure_samples.size(); ++index) {
            const auto& sample = failure_samples[index];
            std::cout << (index == 0u ? "\n" : ",\n")
                      << "    {\"exportIndex\": " << sample.export_index
                      << ", \"className\": \"" << json_escape(sample.class_name)
                      << "\", \"message\": \"" << json_escape(sample.message)
                      << "\"}";
        }
        if (!failure_samples.empty()) std::cout << "\n  ";
        std::cout << "]\n}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "Outlast payload inspection failed: " << error.what() << '\n';
        return 1;
    }
}
