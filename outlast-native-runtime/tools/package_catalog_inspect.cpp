#include "outlast/ue3/package_catalog.hpp"
#include "outlast/ue3/package_reader.hpp"

#include <array>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <new>
#include <string>
#include <utility>
#include <vector>

namespace {

constexpr std::array<const char*, 7> kStatusNames{
    "packageRoot",
    "resolvedExport",
    "missingPackage",
    "missingExport",
    "invalidOuterChain",
    "unsupportedOuterReference",
    "ambiguousExport"
};

constexpr std::array<const char*, 7> kArchetypeStatusNames{
    "resolvedExport",
    "nullReference",
    "missingPackage",
    "missingExport",
    "invalidReference",
    "unsupportedOuterReference",
    "ambiguousExport"
};

constexpr std::array<const char*, 8> kArchetypeChainStatusNames{
    "complete", "nullReference", "missingPackage", "missingExport",
    "invalidReference", "unsupportedOuterReference", "ambiguousExport", "cycle"
};

constexpr std::array<const char*, 8> kClassHierarchyStatusNames{
    "complete",
    "nullClassReference",
    "missingPackage",
    "missingExport",
    "invalidReference",
    "unsupportedOuterReference",
    "ambiguousExport",
    "inheritanceCycle"
};

constexpr std::array<const char*, 8> kReflectionObjectKindNames{
    "class",
    "enum",
    "scriptStruct",
    "function",
    "struct",
    "property",
    "otherResolved",
    "unresolved"
};

std::size_t class_hierarchy_status_index(
    outlast::ue3::ClassHierarchyStatus status) {
    return static_cast<std::size_t>(status);
}

std::size_t archetype_status_index(outlast::ue3::ExportArchetypeStatus status) {
    return static_cast<std::size_t>(status);
}

std::size_t archetype_chain_status_index(outlast::ue3::ArchetypeChainStatus status) {
    return static_cast<std::size_t>(status);
}

std::size_t status_index(outlast::ue3::ImportResolutionStatus status) {
    return static_cast<std::size_t>(status);
}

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
                if (character < 0x20u) {
                    result += "?";
                } else {
                    result.push_back(static_cast<char>(character));
                }
                break;
        }
    }
    return result;
}
struct ClassHierarchyScan {
    std::uint64_t export_count{};
    std::uint64_t chain_entry_count{};
    std::array<std::uint64_t, kClassHierarchyStatusNames.size()> status_counts{};
    std::array<std::uint64_t, kReflectionObjectKindNames.size()> reflection_kind_counts{};
};

ClassHierarchyScan scan_class_hierarchies(
    const outlast::ue3::PackageSnapshot& package,
    const outlast::ue3::PackageCatalog& catalog) {
    const auto hierarchies =
        catalog.resolve_export_class_hierarchies(package.package_id);
    if (hierarchies.size() != package.exports.size()) {
        throw outlast::ue3::PackageError(
            "Class hierarchy count does not match the package export count.");
    }

    ClassHierarchyScan result;
    result.export_count = hierarchies.size();
    for (std::size_t index = 0u; index < hierarchies.size(); ++index) {
        const auto& hierarchy = hierarchies[index];
        if (hierarchy.source_export_index != index) {
            throw outlast::ue3::PackageError(
                "Class hierarchy records are not aligned with export indices.");
        }
        const auto status = class_hierarchy_status_index(hierarchy.status);
        if (status >= result.status_counts.size()) {
            throw outlast::ue3::PackageError(
                "Class hierarchy resolver returned an unknown status.");
        }
        if (hierarchy.status == outlast::ue3::ClassHierarchyStatus::Complete &&
            hierarchy.classes.empty()) {
            throw outlast::ue3::PackageError(
                "A complete class hierarchy contains no class export.");
        }
        if (hierarchy.status == outlast::ue3::ClassHierarchyStatus::NullClassReference &&
            !hierarchy.classes.empty()) {
            throw outlast::ue3::PackageError(
                "A null ClassIndex unexpectedly contains hierarchy entries.");
        }
        ++result.status_counts[status];
        result.chain_entry_count += hierarchy.classes.size();
    }

    const auto reflection_kinds =
        outlast::ue3::classify_export_reflection_kinds(hierarchies);
    if (reflection_kinds.size() != hierarchies.size()) {
        throw outlast::ue3::PackageError(
            "Reflection-kind count does not match the class hierarchy count.");
    }
    for (std::size_t index = 0u; index < reflection_kinds.size(); ++index) {
        if (reflection_kinds[index].source_export_index != index) {
            throw outlast::ue3::PackageError(
                "Reflection-kind records are not aligned with export indices.");
        }
        const auto kind = static_cast<std::size_t>(reflection_kinds[index].kind);
        if (kind >= result.reflection_kind_counts.size()) {
            throw outlast::ue3::PackageError(
                "Reflection-kind classifier returned an unknown kind.");
        }
        ++result.reflection_kind_counts[kind];
    }

    std::uint64_t accounted = 0u;
    for (const auto count : result.status_counts) accounted += count;
    std::uint64_t classified = 0u;
    for (const auto count : result.reflection_kind_counts) classified += count;
    const auto complete_count = result.status_counts[static_cast<std::size_t>(
        outlast::ue3::ClassHierarchyStatus::Complete)];
    const auto unresolved_count = result.reflection_kind_counts[static_cast<std::size_t>(
        outlast::ue3::ReflectionObjectKind::Unresolved)];
    if (accounted != result.export_count ||
        classified != result.export_count ||
        complete_count + unresolved_count != result.export_count) {
        throw outlast::ue3::PackageError(
            "Class hierarchy/reflection-kind counters failed their accounting invariant.");
    }
    return result;
}

void print_class_hierarchy_scan(const ClassHierarchyScan& scan) {
    std::cout << "      \"classHierarchyScan\": {\n"
              << "        \"exportCount\": " << scan.export_count << ",\n"
              << "        \"chainEntryCount\": " << scan.chain_entry_count << ",\n"
              << "        \"statusCounts\": {";
    for (std::size_t status = 0u; status < scan.status_counts.size(); ++status) {
        std::cout << (status == 0u ? "\n" : ",\n")
                  << "          \"" << kClassHierarchyStatusNames[status] << "\": "
                  << scan.status_counts[status];
    }
    std::cout << "\n        }\n      }";
}

struct ArchetypeScan {
    std::uint64_t export_count{};
    std::uint64_t cross_package_owner_count{};
    std::array<std::uint64_t, kArchetypeStatusNames.size()> status_counts{};
};

ArchetypeScan scan_export_archetypes(
    const outlast::ue3::PackageSnapshot& package,
    const outlast::ue3::PackageCatalog& catalog) {
    const auto archetypes = catalog.resolve_export_archetypes(package.package_id);
    if (archetypes.size() != package.exports.size()) {
        throw outlast::ue3::PackageError(
            "Archetype resolution count does not match the package export count.");
    }

    ArchetypeScan result;
    result.export_count = archetypes.size();
    for (std::size_t index = 0u; index < archetypes.size(); ++index) {
        const auto& archetype = archetypes[index];
        if (archetype.source_export_index != index) {
            throw outlast::ue3::PackageError(
                "Archetype records are not aligned with export indices.");
        }
        const auto status = archetype_status_index(archetype.status);
        if (status >= result.status_counts.size()) {
            throw outlast::ue3::PackageError(
                "Archetype resolver returned an unknown status.");
        }
        if (archetype.status == outlast::ue3::ExportArchetypeStatus::ResolvedExport) {
            if (archetype.root_package_id.empty() ||
                archetype.target_package_id.empty() ||
                archetype.target_export_index < 0) {
                throw outlast::ue3::PackageError(
                    "Resolved Archetype reference has an incomplete owner/target.");
            }
            if (archetype.root_package_id != archetype.target_package_id) {
                ++result.cross_package_owner_count;
            }
        } else if (archetype.target_export_index != -1) {
            throw outlast::ue3::PackageError(
                "Unresolved Archetype reference unexpectedly contains an export index.");
        }
        ++result.status_counts[status];
    }

    std::uint64_t accounted = 0u;
    for (const auto count : result.status_counts) accounted += count;
    if (accounted != result.export_count ||
        result.cross_package_owner_count >
            result.status_counts[static_cast<std::size_t>(
                outlast::ue3::ExportArchetypeStatus::ResolvedExport)]) {
        throw outlast::ue3::PackageError(
            "Archetype status/owner counters failed their accounting invariant.");
    }
    return result;
}

void print_archetype_scan(const ArchetypeScan& scan) {
    std::cout << "      \"archetypeScan\": {\n"
              << "        \"exportCount\": " << scan.export_count << ",\n"
              << "        \"crossPackageOwnerCount\": "
              << scan.cross_package_owner_count << ",\n"
              << "        \"statusCounts\": {";
    for (std::size_t status = 0u; status < scan.status_counts.size(); ++status) {
        std::cout << (status == 0u ? "\n" : ",\n")
                  << "          \"" << kArchetypeStatusNames[status] << "\": "
                  << scan.status_counts[status];
    }
    std::cout << "\n        }\n      }";
}

struct ArchetypeChainScan {
    std::uint64_t export_count{};
    std::uint64_t chain_entry_count{};
    std::uint64_t maximum_chain_depth{};
    std::array<std::uint64_t, kArchetypeChainStatusNames.size()> status_counts{};
};

ArchetypeChainScan scan_export_archetype_chains(
    const outlast::ue3::PackageSnapshot& package,
    const outlast::ue3::PackageCatalog& catalog) {
    const auto chains = catalog.resolve_export_archetype_chains(package.package_id);
    if (chains.size() != package.exports.size()) {
        throw outlast::ue3::PackageError(
            "Archetype chain count does not match the package export count.");
    }
    ArchetypeChainScan result;
    result.export_count = chains.size();
    for (std::size_t index = 0u; index < chains.size(); ++index) {
        const auto& chain = chains[index];
        if (chain.source_export_index != index) {
            throw outlast::ue3::PackageError(
                "Archetype chains are not aligned with export indices.");
        }
        const auto status = archetype_chain_status_index(chain.status);
        if (status >= result.status_counts.size()) {
            throw outlast::ue3::PackageError(
                "Archetype chain resolver returned an unknown status.");
        }
        if (chain.status == outlast::ue3::ArchetypeChainStatus::Complete &&
            chain.chain.empty()) {
            throw outlast::ue3::PackageError(
                "A complete Archetype chain contains no template export.");
        }
        if (chain.status == outlast::ue3::ArchetypeChainStatus::NullReference &&
            !chain.chain.empty()) {
            throw outlast::ue3::PackageError(
                "A null source Archetype unexpectedly contains chain entries.");
        }
        if (chain.status == outlast::ue3::ArchetypeChainStatus::Cycle &&
            chain.chain.empty()) {
            throw outlast::ue3::PackageError(
                "An Archetype cycle contains no traversed export.");
        }
        ++result.status_counts[status];
        const auto depth = static_cast<std::uint64_t>(chain.chain.size());
        result.chain_entry_count += depth;
        if (depth > result.maximum_chain_depth) {
            result.maximum_chain_depth = depth;
        }
    }
    std::uint64_t accounted = 0u;
    for (const auto count : result.status_counts) accounted += count;
    if (accounted != result.export_count) {
        throw outlast::ue3::PackageError(
            "Archetype chain status counters failed their accounting invariant.");
    }
    return result;
}

void print_archetype_chain_scan(const ArchetypeChainScan& scan) {
    std::cout << "      \"archetypeChainScan\": {\n"
              << "        \"exportCount\": " << scan.export_count << ",\n"
              << "        \"chainEntryCount\": " << scan.chain_entry_count << ",\n"
              << "        \"maximumChainDepth\": " << scan.maximum_chain_depth << ",\n"
              << "        \"statusCounts\": {";
    for (std::size_t status = 0u; status < scan.status_counts.size(); ++status) {
        std::cout << (status == 0u ? "\n" : ",\n")
                  << "          \"" << kArchetypeChainStatusNames[status] << "\": "
                  << scan.status_counts[status];
    }
    std::cout << "\n        }\n      }";
}

struct PropertyReferenceScan {
    std::uint64_t serial_export_count{};
    std::uint64_t parsed_property_block_count{};
    std::uint64_t failed_property_block_count{};
    std::uint64_t object_property_reference_count{};
    std::uint64_t non_null_object_property_edge_count{};
    std::uint64_t null_object_property_reference_count{};
    std::uint64_t class_property_reference_count{};
    std::uint64_t non_null_class_property_edge_count{};
    std::uint64_t null_class_property_reference_count{};
    std::uint64_t import_target_edge_count{};
    std::uint64_t local_export_target_edge_count{};
    std::uint64_t cross_package_import_target_edge_count{};
    std::uint64_t class_import_target_edge_count{};
    std::uint64_t class_local_export_target_edge_count{};
    std::uint64_t cross_package_class_import_target_edge_count{};
    std::array<std::uint64_t, kStatusNames.size()> resolution_counts{};
    std::array<std::uint64_t, kStatusNames.size()> class_resolution_counts{};
};

PropertyReferenceScan scan_property_references(
    const std::filesystem::path& package_path,
    const outlast::ue3::PackageSnapshot& package,
    const outlast::ue3::PackageCatalog& catalog) {
    outlast::ue3::PackageReader reader(package_path);
    auto graph = outlast::ue3::build_package_object_graph(
        package.summary, package.imports, package.exports, package.dependencies);
    PropertyReferenceScan result;

    for (const auto& export_entry : package.exports) {
        if (export_entry.serial_size == 0) {
            continue;
        }
        ++result.serial_export_count;
        try {
            const auto block = reader.read_tagged_properties(
                export_entry, package.names);
            ++result.parsed_property_block_count;
            const auto references =
                outlast::ue3::append_tagged_property_reference_edges(
                    graph, export_entry.index, block,
                    package.summary.import_count, package.summary.export_count);
            result.object_property_reference_count +=
                references.total_reference_count;
            result.non_null_object_property_edge_count +=
                references.non_null_reference_count;
            result.null_object_property_reference_count +=
                references.null_reference_count;
            result.class_property_reference_count += references.total_class_reference_count;
            result.non_null_class_property_edge_count += references.non_null_class_reference_count;
            result.null_class_property_reference_count += references.null_class_reference_count;
        } catch (const std::bad_alloc&) {
            throw;
        } catch (const std::exception&) {
            // Keep individual parser errors, property names and payload
            // diagnostics in the private payload report, not this summary.
            ++result.failed_property_block_count;
        }
    }

    if (result.parsed_property_block_count + result.failed_property_block_count !=
            result.serial_export_count ||
        result.non_null_object_property_edge_count +
                result.null_object_property_reference_count !=
            result.object_property_reference_count ||
        result.non_null_class_property_edge_count +
                result.null_class_property_reference_count !=
            result.class_property_reference_count) {
        throw outlast::ue3::PackageError(
            "Object/Class property-reference scan counters failed their accounting invariants.");
    }

    const auto resolutions =
        catalog.resolve_tagged_property_references(package.package_id, graph);
    if (resolutions.size() != result.non_null_object_property_edge_count +
                                  result.non_null_class_property_edge_count) {
        throw outlast::ue3::PackageError(
            "Resolved tagged-property count does not match the non-null graph edges.");
    }
    for (const auto& resolution : resolutions) {
        const bool class_reference =
            resolution.relation == outlast::ue3::PackageObjectRelation::TaggedClassPropertyReference;
        auto& counts = class_reference
            ? result.class_resolution_counts
            : result.resolution_counts;
        const auto index = status_index(resolution.status);
        if (index >= counts.size()) {
            throw outlast::ue3::PackageError(
                "Property-reference resolver returned an unknown status.");
        }
        ++counts[index];
        if (resolution.target_kind == outlast::ue3::PackageObjectKind::Import) {
            if (class_reference) ++result.class_import_target_edge_count;
            else ++result.import_target_edge_count;
            if (resolution.status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
                !resolution.root_package_id.empty() &&
                !resolution.target_package_id.empty() &&
                resolution.root_package_id != resolution.target_package_id) {
                if (class_reference) ++result.cross_package_class_import_target_edge_count;
                else ++result.cross_package_import_target_edge_count;
            }
        } else if (resolution.target_kind == outlast::ue3::PackageObjectKind::Export) {
            if (class_reference) ++result.class_local_export_target_edge_count;
            else ++result.local_export_target_edge_count;
        } else {
            throw outlast::ue3::PackageError(
                "Property-reference resolver returned a null or unknown target kind.");
        }
    }

    std::uint64_t resolved_object_total = 0u;
    for (const auto count : result.resolution_counts) resolved_object_total += count;
    std::uint64_t resolved_class_total = 0u;
    for (const auto count : result.class_resolution_counts) resolved_class_total += count;
    if (resolved_object_total != result.non_null_object_property_edge_count ||
        resolved_class_total != result.non_null_class_property_edge_count ||
        result.import_target_edge_count + result.local_export_target_edge_count !=
            result.non_null_object_property_edge_count ||
        result.class_import_target_edge_count + result.class_local_export_target_edge_count !=
            result.non_null_class_property_edge_count ||
        result.cross_package_import_target_edge_count > result.import_target_edge_count ||
        result.cross_package_class_import_target_edge_count > result.class_import_target_edge_count) {
        throw outlast::ue3::PackageError(
            "Object/Class property-reference resolution counters failed their accounting invariants.");
    }
    return result;
}

void print_property_reference_scan(const PropertyReferenceScan& scan) {
    std::cout << "      \"propertyReferenceScan\": {\n"
              << "        \"serialExportCount\": " << scan.serial_export_count << ",\n"
              << "        \"parsedPropertyBlockCount\": " << scan.parsed_property_block_count << ",\n"
              << "        \"failedPropertyBlockCount\": " << scan.failed_property_block_count << ",\n"
              << "        \"objectPropertyReferenceCount\": " << scan.object_property_reference_count << ",\n"
              << "        \"nonNullObjectPropertyEdgeCount\": " << scan.non_null_object_property_edge_count << ",\n"
              << "        \"nullObjectPropertyReferenceCount\": " << scan.null_object_property_reference_count << ",\n"
              << "        \"classPropertyReferenceCount\": " << scan.class_property_reference_count << ",\n"
              << "        \"nonNullClassPropertyEdgeCount\": " << scan.non_null_class_property_edge_count << ",\n"
              << "        \"nullClassPropertyReferenceCount\": " << scan.null_class_property_reference_count << ",\n"
              << "        \"importTargetEdgeCount\": " << scan.import_target_edge_count << ",\n"
              << "        \"localExportTargetEdgeCount\": " << scan.local_export_target_edge_count << ",\n"
              << "        \"crossPackageImportTargetEdgeCount\": " << scan.cross_package_import_target_edge_count << ",\n"
              << "        \"classImportTargetEdgeCount\": " << scan.class_import_target_edge_count << ",\n"
              << "        \"classLocalExportTargetEdgeCount\": " << scan.class_local_export_target_edge_count << ",\n"
              << "        \"crossPackageClassImportTargetEdgeCount\": " << scan.cross_package_class_import_target_edge_count << ",\n"
              << "        \"resolutionCounts\": {";
    for (std::size_t status = 0u; status < scan.resolution_counts.size(); ++status) {
        std::cout << (status == 0u ? "\n" : ",\n")
                  << "          \"" << kStatusNames[status] << "\": "
                  << scan.resolution_counts[status];
    }
    std::cout << "\n        },\n"
              << "        \"classResolutionCounts\": {";
    for (std::size_t status = 0u; status < scan.class_resolution_counts.size(); ++status) {
        std::cout << (status == 0u ? "\n" : ",\n")
                  << "          \"" << kStatusNames[status] << "\": "
                  << scan.class_resolution_counts[status];
    }
    std::cout << "\n        },\n"
              << "        \"reflectionObjectKindCounts\": {";
    for (std::size_t kind = 0u; kind < scan.reflection_kind_counts.size(); ++kind) {
        std::cout << (kind == 0u ? "\n" : ",\n")
                  << "          \"" << kReflectionObjectKindNames[kind] << "\": "
                  << scan.reflection_kind_counts[kind];
    }
    std::cout << "\n        }\n      }\n";
}



}  // namespace

int main(int argc, char** argv) {
    bool enable_property_reference_scan = false;
    int first_package_argument = 1;
    if (argc > 1 && std::string(argv[1]) == "--property-refs") {
        enable_property_reference_scan = true;
        first_package_argument = 2;
    }
    if (argc - first_package_argument < 2) {
        std::cerr << "usage: outlast_catalog_inspect [--property-refs] "
                  << "<package.upk> <package.upk> [more.upk ...]\n";
        return 2;
    }

    try {
        outlast::ue3::PackageCatalog catalog;
        std::vector<std::string> package_ids;
        std::vector<std::filesystem::path> package_paths;
        package_ids.reserve(static_cast<std::size_t>(argc - first_package_argument));
        package_paths.reserve(static_cast<std::size_t>(argc - first_package_argument));

        for (int argument = first_package_argument; argument < argc; ++argument) {
            const std::filesystem::path path(argv[argument]);
            auto snapshot = outlast::ue3::load_package_snapshot(path);
            package_ids.push_back(snapshot.package_id);
            package_paths.push_back(path);
            catalog.add_package(std::move(snapshot));
        }

        std::array<std::uint64_t, kStatusNames.size()> total_statuses{};
        std::uint64_t total_imports = 0u;
        std::uint64_t total_cross_package_outer_resolutions = 0u;
        std::array<std::uint64_t, kClassHierarchyStatusNames.size()>
            total_class_hierarchy_statuses{};
        std::uint64_t total_class_hierarchy_entries = 0u;
        std::array<std::uint64_t, kReflectionObjectKindNames.size()>
            total_reflection_object_kind_counts{};
        std::array<std::uint64_t, kArchetypeStatusNames.size()>
            total_archetype_statuses{};
        std::uint64_t total_archetype_exports = 0u;
        std::uint64_t total_cross_package_archetype_owners = 0u;
        std::array<std::uint64_t, kArchetypeChainStatusNames.size()>
            total_archetype_chain_statuses{};
        std::uint64_t total_archetype_chain_exports = 0u;
        std::uint64_t total_archetype_chain_entries = 0u;
        std::uint64_t maximum_archetype_chain_depth = 0u;
        std::array<std::uint64_t, kStatusNames.size()> total_property_reference_statuses{};
        std::uint64_t total_property_reference_count = 0u;
        std::uint64_t total_non_null_property_edges = 0u;
        std::uint64_t total_null_property_references = 0u;
        std::uint64_t total_cross_package_object_property_owner_edges = 0u;
        std::array<std::uint64_t, kStatusNames.size()> total_class_property_reference_statuses{};
        std::uint64_t total_class_property_reference_count = 0u;
        std::uint64_t total_non_null_class_property_edges = 0u;
        std::uint64_t total_null_class_property_references = 0u;
        std::uint64_t total_cross_package_class_property_owner_edges = 0u;

        std::cout << "{\n  \"packageCount\": " << catalog.size() << ",\n"
                  << "  \"propertyReferenceScanEnabled\": "
                  << (enable_property_reference_scan ? "true" : "false") << ",\n"
                  << "  \"packages\": [\n";
        for (std::size_t package_index = 0u;
             package_index < package_ids.size(); ++package_index) {
            const auto resolutions = catalog.resolve_imports(package_ids[package_index]);
            const auto* package = catalog.find_package(package_ids[package_index]);
            if (package == nullptr) {
                throw outlast::ue3::PackageError("Registered package disappeared from the catalog.");
            }

            std::array<std::uint64_t, kStatusNames.size()> statuses{};
            std::uint64_t cross_package_outer_resolutions = 0u;
            for (const auto& resolution : resolutions) {
                const auto index = status_index(resolution.status);
                if (index >= statuses.size()) {
                    throw outlast::ue3::PackageError("Package catalog returned an unknown import status.");
                }
                ++statuses[index];
                ++total_statuses[index];
                if (resolution.status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
                    !resolution.root_package_id.empty() &&
                    !resolution.target_package_id.empty() &&
                    resolution.root_package_id != resolution.target_package_id) {
                    ++cross_package_outer_resolutions;
                }
            }
            total_imports += resolutions.size();
            total_cross_package_outer_resolutions += cross_package_outer_resolutions;
            const auto class_hierarchy = scan_class_hierarchies(*package, catalog);
            total_class_hierarchy_entries += class_hierarchy.chain_entry_count;
            for (std::size_t status = 0u;
                 status < total_class_hierarchy_statuses.size(); ++status) {
                total_class_hierarchy_statuses[status] +=
                    class_hierarchy.status_counts[status];
            }
            for (std::size_t kind = 0u;
                 kind < total_reflection_object_kind_counts.size(); ++kind) {
                total_reflection_object_kind_counts[kind] +=
                    class_hierarchy.reflection_kind_counts[kind];
            }
            const auto archetypes = scan_export_archetypes(*package, catalog);
            total_archetype_exports += archetypes.export_count;
            total_cross_package_archetype_owners += archetypes.cross_package_owner_count;
            for (std::size_t status = 0u;
                 status < total_archetype_statuses.size(); ++status) {
                total_archetype_statuses[status] += archetypes.status_counts[status];
            }
            const auto archetype_chains =
                scan_export_archetype_chains(*package, catalog);
            if (archetype_chains.export_count != archetypes.export_count) {
                throw outlast::ue3::PackageError(
                    "Archetype chain scan does not cover the direct Archetype scan exports.");
            }
            total_archetype_chain_exports += archetype_chains.export_count;
            total_archetype_chain_entries += archetype_chains.chain_entry_count;
            if (archetype_chains.maximum_chain_depth > maximum_archetype_chain_depth) {
                maximum_archetype_chain_depth = archetype_chains.maximum_chain_depth;
            }
            for (std::size_t status = 0u;
                 status < total_archetype_chain_statuses.size(); ++status) {
                total_archetype_chain_statuses[status] +=
                    archetype_chains.status_counts[status];
            }

            std::cout << "    {\n"
                      << "      \"packageId\": \"" << json_escape(package->package_id) << "\",\n"
                      << "      \"importCount\": " << resolutions.size() << ",\n"
                      << "      \"exportCount\": " << package->exports.size() << ",\n"
                      << "      \"crossPackageOuterResolutionCount\": "
                      << cross_package_outer_resolutions << ",\n"
                      << "      \"resolutionCounts\": {";
            for (std::size_t status = 0u; status < statuses.size(); ++status) {
                std::cout << (status == 0u ? "\n" : ",\n")
                          << "        \"" << kStatusNames[status] << "\": "
                          << statuses[status];
            }
            std::cout << "\n      },\n";
            print_class_hierarchy_scan(class_hierarchy);
            std::cout << ",\n";
            print_archetype_scan(archetypes);
            std::cout << ",\n";
            print_archetype_chain_scan(archetype_chains);
            if (enable_property_reference_scan) {
                const auto scan = scan_property_references(
                    package_paths[package_index], *package, catalog);
                total_property_reference_count += scan.object_property_reference_count;
                total_non_null_property_edges += scan.non_null_object_property_edge_count;
                total_null_property_references += scan.null_object_property_reference_count;
                total_class_property_reference_count += scan.class_property_reference_count;
                total_non_null_class_property_edges += scan.non_null_class_property_edge_count;
                total_null_class_property_references += scan.null_class_property_reference_count;
                total_cross_package_object_property_owner_edges +=
                    scan.cross_package_import_target_edge_count;
                total_cross_package_class_property_owner_edges +=
                    scan.cross_package_class_import_target_edge_count;
                for (std::size_t status = 0u;
                     status < total_class_property_reference_statuses.size(); ++status) {
                    total_class_property_reference_statuses[status] +=
                        scan.class_resolution_counts[status];
                }
                for (std::size_t status = 0u;
                     status < total_property_reference_statuses.size(); ++status) {
                    total_property_reference_statuses[status] +=
                        scan.resolution_counts[status];
                }
                std::cout << ",\n";
                print_property_reference_scan(scan);
                std::cout << "    }";
            } else {
                std::cout << "\n    }";
            }
            std::cout << (package_index + 1u == package_ids.size() ? "\n" : ",\n");
        }

        std::cout << "  ],\n"
                  << "  \"totalImports\": " << total_imports << ",\n"
                  << "  \"totalCrossPackageOuterResolutionCount\": "
                  << total_cross_package_outer_resolutions << ",\n"
                  << "  \"totalResolutionCounts\": {";
        for (std::size_t status = 0u; status < total_statuses.size(); ++status) {
            std::cout << (status == 0u ? "\n" : ",\n")
                      << "    \"" << kStatusNames[status] << "\": "
                      << total_statuses[status];
        }
        std::cout << "\n  },\n"
                  << "  \"totalClassHierarchyEntryCount\": "
                  << total_class_hierarchy_entries << ",\n"
                  << "  \"totalClassHierarchyStatusCounts\": {";
        for (std::size_t status = 0u;
             status < total_class_hierarchy_statuses.size(); ++status) {
            std::cout << (status == 0u ? "\n" : ",\n")
                      << "    \"" << kClassHierarchyStatusNames[status] << "\": "
                      << total_class_hierarchy_statuses[status];
        }
        std::cout << "\n  },\n"
                  << "  \"totalReflectionObjectKindCounts\": {";
        for (std::size_t kind = 0u;
             kind < total_reflection_object_kind_counts.size(); ++kind) {
            std::cout << (kind == 0u ? "\n" : ",\n")
                      << "    \"" << kReflectionObjectKindNames[kind] << "\": "
                      << total_reflection_object_kind_counts[kind];
        }
        std::cout << "\n  },\n"
                  << "  \"totalArchetypeExportCount\": "
                  << total_archetype_exports << ",\n"
                  << "  \"totalCrossPackageArchetypeOwnerCount\": "
                  << total_cross_package_archetype_owners << ",\n"
                  << "  \"totalArchetypeStatusCounts\": {";
        for (std::size_t status = 0u; status < total_archetype_statuses.size(); ++status) {
            std::cout << (status == 0u ? "\n" : ",\n")
                      << "    \"" << kArchetypeStatusNames[status] << "\": "
                      << total_archetype_statuses[status];
        }
        std::cout << "\n  }";
        if (enable_property_reference_scan) {
            std::cout << ",\n"
                      << "  \"totalObjectPropertyReferenceCount\": "
                      << total_property_reference_count << ",\n"
                      << "  \"totalNonNullObjectPropertyEdgeCount\": "
                      << total_non_null_property_edges << ",\n"
                      << "  \"totalNullObjectPropertyReferenceCount\": "
                      << total_null_property_references << ",\n"
                      << "  \"totalClassPropertyReferenceCount\": "
                      << total_class_property_reference_count << ",\n"
                      << "  \"totalNonNullClassPropertyEdgeCount\": "
                      << total_non_null_class_property_edges << ",\n"
                      << "  \"totalNullClassPropertyReferenceCount\": "
                      << total_null_class_property_references << ",\n"
                      << "  \"totalCrossPackageClassPropertyOwnerEdgeCount\": "
                      << total_cross_package_class_property_owner_edges << ",\n"
                      << "  \"totalClassPropertyReferenceResolutionCounts\": {";
            for (std::size_t status = 0u;
                 status < total_class_property_reference_statuses.size(); ++status) {
                std::cout << (status == 0u ? "\n" : ",\n")
                          << "    \"" << kStatusNames[status] << "\": "
                          << total_class_property_reference_statuses[status];
            }
            std::cout << "\n  },\n"
                      << "  \"totalCrossPackageObjectPropertyOwnerEdgeCount\": "
                      << total_cross_package_object_property_owner_edges << ",\n"
                      << "  \"totalPropertyReferenceResolutionCounts\": {";
            for (std::size_t status = 0u;
                 status < total_property_reference_statuses.size(); ++status) {
                std::cout << (status == 0u ? "\n" : ",\n")
                          << "    \"" << kStatusNames[status] << "\": "
                          << total_property_reference_statuses[status];
            }
            std::cout << "\n  }";
        }
        std::cout << ",\n"
                  << "  \"totalArchetypeChainExportCount\": "
                  << total_archetype_chain_exports << ",\n"
                  << "  \"totalArchetypeChainEntryCount\": "
                  << total_archetype_chain_entries << ",\n"
                  << "  \"maximumArchetypeChainDepth\": "
                  << maximum_archetype_chain_depth << ",\n"
                  << "  \"totalArchetypeChainStatusCounts\": {";
        for (std::size_t status = 0u;
             status < total_archetype_chain_statuses.size(); ++status) {
            std::cout << (status == 0u ? "\n" : ",\n")
                      << "    \"" << kArchetypeChainStatusNames[status] << "\": "
                      << total_archetype_chain_statuses[status];
        }
        std::cout << "\n  }\n";
        std::cout << "\n}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "UE3 package catalog inspection failed: " << error.what() << '\n';
        return 1;
    }
}
