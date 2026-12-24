#pragma once

#include "outlast/ue3/package_reader.hpp"

#include <cstddef>
#include <cstdint>
#include <string>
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
    DependsMap,
    TaggedPropertyReference,
    TaggedClassPropertyReference
};

struct PackageObjectEdge {
    PackageObjectReference source;
    PackageObjectRelation relation{};
    PackageObjectReference target;
    // Populated only for tagged property/class reference edges.
    std::string property_name;
    std::int32_t property_array_index{};
};

struct TaggedPropertyReferenceStats {
    std::size_t total_reference_count{};
    std::size_t non_null_reference_count{};
    std::size_t null_reference_count{};
    std::size_t total_class_reference_count{};
    std::size_t non_null_class_reference_count{};
    std::size_t null_class_reference_count{};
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

// Appends graph edges for decoded ObjectProperty and ClassProperty values. Opaque structs,
// arrays and native tails are intentionally excluded until their layouts are
// supported by measured Outlast data. Null object references are counted but
// do not create graph edges.
TaggedPropertyReferenceStats append_tagged_property_reference_edges(
    PackageObjectGraph& graph,
    std::uint32_t source_export_index,
    const TaggedPropertyBlock& property_block,
    std::uint32_t import_count,
    std::uint32_t export_count);

}  // namespace outlast::ue3
