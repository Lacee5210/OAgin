#pragma once

#include "outlast/ue3/object_graph.hpp"

#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

namespace outlast::ue3 {

struct ObjectPathSegment {
    std::string name;
    std::int32_t name_number{};
};

struct PackageSnapshot {
    std::string package_id;
    PackageSummary summary;
    std::vector<NameEntry> names;
    std::vector<ImportEntry> imports;
    std::vector<ExportEntry> exports;
    DependencyTable dependencies;
};

enum class ImportResolutionStatus : std::uint8_t {
    PackageRoot,
    ResolvedExport,
    MissingPackage,
    MissingExport,
    InvalidOuterChain,
    UnsupportedOuterReference,
    AmbiguousExport
};

struct ImportResolution {
    std::uint32_t import_index{};
    ImportResolutionStatus status{ImportResolutionStatus::InvalidOuterChain};
    // Namespace root named by the source import path. The resolved export may
    // be physically owned by another package whose export Outer is an import.
    std::string root_package_id;
    std::string target_package_id;
    std::int32_t target_export_index{-1};
    std::vector<ObjectPathSegment> object_path;
};

struct TaggedPropertyReferenceResolution {
    std::uint32_t source_export_index{};
    PackageObjectRelation relation{PackageObjectRelation::TaggedPropertyReference};
    std::string property_name;
    std::int32_t property_array_index{};
    PackageObjectKind target_kind{PackageObjectKind::Null};
    ImportResolutionStatus status{ImportResolutionStatus::InvalidOuterChain};
    std::string root_package_id;
    std::string target_package_id;
    std::int32_t target_export_index{-1};
};

enum class ExportArchetypeStatus : std::uint8_t {
    ResolvedExport,
    NullReference,
    MissingPackage,
    MissingExport,
    InvalidReference,
    UnsupportedOuterReference,
    AmbiguousExport
};

struct ExportArchetypeResolution {
    std::uint32_t source_export_index{};
    ExportArchetypeStatus status{ExportArchetypeStatus::InvalidReference};
    // Namespace root can differ from the package physically owning the export.
    std::string root_package_id;
    std::string target_package_id;
    std::int32_t target_export_index{-1};
};

enum class ArchetypeChainStatus : std::uint8_t {
    Complete,
    NullReference,
    MissingPackage,
    MissingExport,
    InvalidReference,
    UnsupportedOuterReference,
    AmbiguousExport,
    Cycle
};

struct ArchetypeChainEntry {
    std::string package_id;
    std::uint32_t export_index{};
    std::string object_name;
};

struct ExportArchetypeChain {
    std::uint32_t source_export_index{};
    ArchetypeChainStatus status{ArchetypeChainStatus::InvalidReference};
    // Starts at the source export's Archetype and follows each target's
    // Archetype reference until null, an unresolved reference, or a cycle.
    std::vector<ArchetypeChainEntry> chain;
};

enum class ClassHierarchyStatus : std::uint8_t {
    Complete,
    NullClassReference,
    MissingPackage,
    MissingExport,
    InvalidReference,
    UnsupportedOuterReference,
    AmbiguousExport,
    InheritanceCycle
};

struct ClassHierarchyEntry {
    std::string package_id;
    std::uint32_t export_index{};
    std::string object_name;
};

struct ExportClassHierarchy {
    std::uint32_t source_export_index{};
    ClassHierarchyStatus status{ClassHierarchyStatus::InvalidReference};
    // Starts at the source export's ClassIndex target, then follows each
    // class export's SuperIndex until null or an explicit unresolved status.
    std::vector<ClassHierarchyEntry> classes;
};

enum class ReflectionObjectKind : std::uint8_t {
    Class,
    Enum,
    ScriptStruct,
    Function,
    Struct,
    Property,
    OtherResolved,
    Unresolved
};

struct ExportReflectionKind {
    std::uint32_t source_export_index{};
    ReflectionObjectKind kind{ReflectionObjectKind::Unresolved};
};

// Classifies only resolved ClassIndex/SuperIndex metadata. It does not read
// UObject payloads or infer serialized UClass/UEnum member layouts.
std::vector<ExportReflectionKind> classify_export_reflection_kinds(
    const std::vector<ExportClassHierarchy>& hierarchies);

// Reads only package metadata/tables and builds the package-local graph.
// Export serial payloads are not read by this factory.
PackageSnapshot load_package_snapshot(const std::filesystem::path& package_path);

class PackageCatalog final {
public:
    void add_package(PackageSnapshot package);
    const PackageSnapshot* find_package(const std::string& package_id) const;

    // Resolves each import's outer chain against packages already registered.
    // Package-root imports resolve to PackageRoot; child imports resolve to a
    // target export only when the complete outer/name path is unique.
    std::vector<ImportResolution> resolve_imports(
        const std::string& source_package_id) const;

    // Resolves direct decoded ObjectProperty edges against local exports and
    // the registered cross-package import catalog. Unresolved imports retain
    // their explicit ImportResolutionStatus rather than being guessed.
    std::vector<TaggedPropertyReferenceResolution> resolve_tagged_property_references(
        const std::string& source_package_id,
        const PackageObjectGraph& graph) const;

    // Resolves each export's signed Archetype reference against local exports
    // and the registered package catalog. Imported namespace roots and physical
    // export owners are preserved separately; no UObject is instantiated and
    // no archetype/template chain is traversed.
    std::vector<ExportArchetypeResolution> resolve_export_archetypes(
        const std::string& source_package_id) const;

    // Follows each export's Archetype/template chain across local and
    // imported package references. Reports null, unresolved and cyclic chains
    // explicitly; this is metadata traversal only and does not instantiate UObject.
    std::vector<ExportArchetypeChain> resolve_export_archetype_chains(
        const std::string& source_package_id) const;

    // Resolves each export's ClassIndex and follows the referenced UClass
    // SuperIndex chain across registered package imports. The result contains
    // metadata only; it does not instantiate UObject or deserialize class fields.
    std::vector<ExportClassHierarchy> resolve_export_class_hierarchies(
        const std::string& source_package_id) const;

    std::size_t size() const noexcept { return packages_.size(); }

private:
    std::vector<PackageSnapshot> packages_;
};

}  // namespace outlast::ue3
