#include "outlast/ue3/object_graph.hpp"

#include <limits>
#include <sstream>
#include <string>

namespace outlast::ue3 {

PackageObjectReference resolve_package_index(
    std::int32_t package_index,
    std::uint32_t import_count,
    std::uint32_t export_count) {
    if (package_index == 0) {
        return {};
    }
    if (package_index > 0) {
        const auto one_based = static_cast<std::uint32_t>(package_index);
        if (one_based > export_count) {
            throw PackageError("Package object reference points past the export table.");
        }
        return {PackageObjectKind::Export, one_based - 1u};
    }

    // Widen before negation so INT32_MIN is handled without signed overflow.
    const auto one_based = static_cast<std::uint64_t>(
        -static_cast<std::int64_t>(package_index));
    if (one_based > import_count) {
        throw PackageError("Package object reference points past the import table.");
    }
    return {PackageObjectKind::Import, static_cast<std::uint32_t>(one_based - 1u)};
}

PackageObjectGraph build_package_object_graph(
    const PackageSummary& summary,
    const std::vector<ImportEntry>& imports,
    const std::vector<ExportEntry>& exports,
    const DependencyTable& dependencies) {
    if (imports.size() != summary.import_count) {
        throw PackageError("Object graph import count differs from the package summary.");
    }
    if (exports.size() != summary.export_count) {
        throw PackageError("Object graph export count differs from the package summary.");
    }
    if (dependencies.entries.size() != summary.export_count) {
        throw PackageError("Object graph dependency entry count differs from the export count.");
    }

    PackageObjectGraph graph;
    graph.import_node_count = summary.import_count;
    graph.export_node_count = summary.export_count;

    const auto append_edge = [&](PackageObjectReference source,
                                 PackageObjectRelation relation,
                                 std::int32_t raw_target) {
        const auto target = resolve_package_index(
            raw_target, summary.import_count, summary.export_count);
        if (!target.is_null()) {
            graph.edges.push_back(PackageObjectEdge{source, relation, target});
        }
    };

    for (std::uint32_t index = 0u; index < summary.import_count; ++index) {
        if (imports[index].index != index) {
            throw PackageError("Import table indices are not contiguous.");
        }
        append_edge(
            PackageObjectReference{PackageObjectKind::Import, index},
            PackageObjectRelation::ImportOuter,
            imports[index].package_index);
    }

    for (std::uint32_t index = 0u; index < summary.export_count; ++index) {
        const auto& item = exports[index];
        if (item.index != index) {
            throw PackageError("Export table indices are not contiguous.");
        }
        const PackageObjectReference source{PackageObjectKind::Export, index};
        append_edge(source, PackageObjectRelation::ExportClass, item.class_index);
        append_edge(source, PackageObjectRelation::ExportSuper, item.super_index);
        append_edge(source, PackageObjectRelation::ExportOuter, item.package_index);
        append_edge(source, PackageObjectRelation::ExportArchetype, item.archetype);

        const auto& dependency = dependencies.entries[index];
        if (dependency.export_index != index) {
            throw PackageError("Dependency table entries are not aligned with export indices.");
        }
        for (const auto raw_target : dependency.package_indices) {
            append_edge(source, PackageObjectRelation::DependsMap, raw_target);
        }
    }

    return graph;
}

}  // namespace outlast::ue3
