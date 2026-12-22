#pragma once

#include "outlast/ue3/package_reader.hpp"

#include <cstdint>
#include <vector>

namespace outlast::ue3 {

enum class PackageObjectKind : std::uint8_t {
    Null,
    Import,
    Export
};

struct PackageObjectReference {
    PackageObjectKind kind{PackageObjectKind::Null};
    std::uint32_t index{};

    bool is_null() const noexcept { return kind == PackageObjectKind::Null; }
};

enum class PackageObjectRelation : std::uint8_t {
    ImportOuter,
    ExportClass,
    ExportSuper,
    ExportOuter,
    ExportArchetype,
    DependsMap
};

struct PackageObjectEdge {
    PackageObjectReference source;
    PackageObjectRelation relation{};
    PackageObjectReference target;
};

struct PackageObjectGraph {
    std::uint32_t import_node_count{};
    std::uint32_t export_node_count{};
    std::vector<PackageObjectEdge> edges;
};

// UE3 package indices are signed: zero is null, positive values address
// exports (1-based), and negative values address imports (1-based).
PackageObjectReference resolve_package_index(
    std::int32_t package_index,
    std::uint32_t import_count,
    std::uint32_t export_count);

// Builds the local package-reference graph from already parsed tables.
// Imported objects remain import nodes; resolving them into other packages
// is a later package-loading step. No proprietary object payload is read.
PackageObjectGraph build_package_object_graph(
    const PackageSummary& summary,
    const std::vector<ImportEntry>& imports,
    const std::vector<ExportEntry>& exports,
    const DependencyTable& dependencies);

}  // namespace outlast::ue3
