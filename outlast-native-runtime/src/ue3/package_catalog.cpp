#include "outlast/ue3/package_catalog.hpp"

#include "outlast/ue3/package_reader.hpp"

#include <algorithm>
#include <cctype>
#include <limits>
#include <unordered_map>
#include <unordered_set>
#include <utility>

namespace outlast::ue3 {
namespace {

std::string canonical_name(const std::string& value) {
    std::string result;
    result.reserve(value.size());
    for (const char raw_character : value) {
        const auto character = static_cast<unsigned char>(raw_character);
        result.push_back(static_cast<char>(
            character >= static_cast<unsigned char>('A') &&
                    character <= static_cast<unsigned char>('Z')
                ? character + static_cast<unsigned char>('a' - 'A')
                : character));
    }
    return result;
}

bool same_segment(const ObjectPathSegment& left,
                  const ObjectPathSegment& right) {
    return canonical_name(left.name) == canonical_name(right.name) &&
           left.name_number == right.name_number;
}

bool same_path(const std::vector<ObjectPathSegment>& left,
               const std::vector<ObjectPathSegment>& right) {
    if (left.size() != right.size()) {
        return false;
    }
    for (std::size_t index = 0u; index < left.size(); ++index) {
        if (!same_segment(left[index], right[index])) {
            return false;
        }
    }
    return true;
}

ImportResolutionStatus build_import_path(
    const PackageSnapshot& source,
    std::uint32_t import_index,
    std::string& root_package_name,
    std::vector<ObjectPathSegment>& object_path) {
    object_path.clear();
    root_package_name.clear();

    if (import_index >= source.imports.size()) {
        return ImportResolutionStatus::InvalidOuterChain;
    }

    // UE3 outer chains can cross the source package's two object namespaces:
    // an import may be nested below a local export, and that export may in turn
    // be nested below another import. Track both namespaces independently so
    // mixed cycles are rejected without guessing an external package path.
    enum class NodeKind : std::uint8_t { Import, Export };
    NodeKind current_kind = NodeKind::Import;
    std::size_t current_index = import_index;
    std::unordered_set<std::uint32_t> visited_imports;
    std::unordered_set<std::uint32_t> visited_exports;
    std::vector<ObjectPathSegment> reversed_path;

    const auto maximum_depth = source.imports.size() + source.exports.size() + 1u;
    for (std::size_t depth = 0u; depth < maximum_depth; ++depth) {
        if (current_kind == NodeKind::Import) {
            if (current_index >= source.imports.size()) {
                return ImportResolutionStatus::InvalidOuterChain;
            }
            const auto index = static_cast<std::uint32_t>(current_index);
            if (!visited_imports.insert(index).second) {
                return ImportResolutionStatus::InvalidOuterChain;
            }

            const auto& item = source.imports[index];
            reversed_path.push_back(ObjectPathSegment{
                item.object_name, item.object_name_number});

            if (item.package_index == 0) {
                root_package_name = item.object_name;
                reversed_path.pop_back();
                std::reverse(reversed_path.begin(), reversed_path.end());
                object_path = std::move(reversed_path);
                return ImportResolutionStatus::ResolvedExport;
            }
            if (item.package_index < 0) {
                const auto outer = static_cast<std::uint64_t>(
                    -static_cast<std::int64_t>(item.package_index) - 1);
                if (outer >= source.imports.size()) {
                    return ImportResolutionStatus::InvalidOuterChain;
                }
                current_kind = NodeKind::Import;
                current_index = static_cast<std::size_t>(outer);
            } else {
                const auto outer = static_cast<std::uint64_t>(item.package_index - 1);
                if (outer >= source.exports.size()) {
                    return ImportResolutionStatus::InvalidOuterChain;
                }
                current_kind = NodeKind::Export;
                current_index = static_cast<std::size_t>(outer);
            }
            continue;
        }

        if (current_index >= source.exports.size()) {
            return ImportResolutionStatus::InvalidOuterChain;
        }
        const auto index = static_cast<std::uint32_t>(current_index);
        if (!visited_exports.insert(index).second) {
            return ImportResolutionStatus::InvalidOuterChain;
        }

        const auto& item = source.exports[index];
        reversed_path.push_back(ObjectPathSegment{
            item.object_name, item.object_name_number});

        if (item.package_index == 0) {
            // This chain terminates in an export owned by the source package,
            // not in an imported package root. It cannot identify an external
            // package against which the import can be resolved.
            return ImportResolutionStatus::UnsupportedOuterReference;
        }
        if (item.package_index < 0) {
            const auto outer = static_cast<std::uint64_t>(
                -static_cast<std::int64_t>(item.package_index) - 1);
            if (outer >= source.imports.size()) {
                return ImportResolutionStatus::InvalidOuterChain;
            }
            current_kind = NodeKind::Import;
            current_index = static_cast<std::size_t>(outer);
        } else {
            const auto outer = static_cast<std::uint64_t>(item.package_index - 1);
            if (outer >= source.exports.size()) {
                return ImportResolutionStatus::InvalidOuterChain;
            }
            current_kind = NodeKind::Export;
            current_index = static_cast<std::size_t>(outer);
        }
    }

    return ImportResolutionStatus::InvalidOuterChain;
}

// Builds an export's full package-root namespace path. Export outers may be
// local exports (positive package indices) or imported objects (negative
// package indices). For an imported outer, build_import_path preserves the
// complete root/object path and its bounds/cycle checks.
ImportResolutionStatus build_export_path(
    const PackageSnapshot& package,
    std::uint32_t export_index,
    std::string& root_package_name,
    std::vector<ObjectPathSegment>& result) {
    result.clear();
    root_package_name.clear();
    std::unordered_set<std::uint32_t> visited;
    std::vector<ObjectPathSegment> reversed_local_path;
    std::uint32_t current = export_index;

    for (std::size_t depth = 0u; depth <= package.exports.size(); ++depth) {
        if (current >= package.exports.size() || !visited.insert(current).second) {
            return ImportResolutionStatus::InvalidOuterChain;
        }
        const auto& item = package.exports[current];
        const ObjectPathSegment segment{item.object_name, item.object_name_number};

        if (item.package_index == 0) {
            root_package_name = package.package_id;
            reversed_local_path.push_back(segment);
            result.assign(reversed_local_path.rbegin(), reversed_local_path.rend());
            return ImportResolutionStatus::ResolvedExport;
        }

        if (item.package_index < 0) {
            const auto one_based_import = static_cast<std::uint64_t>(
                -static_cast<std::int64_t>(item.package_index));
            if (one_based_import == 0u ||
                one_based_import > package.imports.size()) {
                return ImportResolutionStatus::InvalidOuterChain;
            }
            const auto import_index =
                static_cast<std::uint32_t>(one_based_import - 1u);
            const auto status = build_import_path(
                package, import_index, root_package_name, result);
            if (status != ImportResolutionStatus::ResolvedExport) {
                return status;
            }
            result.push_back(segment);
            result.insert(
                result.end(), reversed_local_path.rbegin(), reversed_local_path.rend());
            return ImportResolutionStatus::ResolvedExport;
        }

        reversed_local_path.push_back(segment);
        const auto one_based_outer = static_cast<std::uint64_t>(item.package_index);
        if (one_based_outer == 0u || one_based_outer > package.exports.size()) {
            return ImportResolutionStatus::InvalidOuterChain;
        }
        current = static_cast<std::uint32_t>(one_based_outer - 1u);
    }
    return ImportResolutionStatus::InvalidOuterChain;
}

}  // namespace

PackageSnapshot load_package_snapshot(const std::filesystem::path& package_path) {
    const auto package_id = package_path.stem().string();
    if (package_id.empty()) {
        throw PackageError("Package catalog requires a non-empty package file stem.");
    }

    PackageReader reader(package_path);
    PackageSnapshot snapshot;
    snapshot.package_id = package_id;
    snapshot.summary = reader.summary();
    snapshot.names = reader.read_name_table();
    snapshot.imports = reader.read_import_table(snapshot.names);
    snapshot.exports = reader.read_export_table(snapshot.names);
    snapshot.dependencies = reader.read_dependency_table();
    (void)build_package_object_graph(
        snapshot.summary, snapshot.imports, snapshot.exports, snapshot.dependencies);
    return snapshot;
}

void PackageCatalog::add_package(PackageSnapshot package) {
    if (package.package_id.empty()) {
        throw PackageError("Cannot register a package with an empty package ID.");
    }
    if (find_package(package.package_id) != nullptr) {
        throw PackageError("Package catalog contains a duplicate package ID.");
    }

    if (package.names.size() != package.summary.name_count ||
        package.imports.size() != package.summary.import_count ||
        package.exports.size() != package.summary.export_count ||
        package.dependencies.entries.size() != package.summary.export_count) {
        throw PackageError("Package snapshot table counts do not match its summary.");
    }
    for (std::uint32_t index = 0u; index < package.imports.size(); ++index) {
        if (package.imports[index].index != index) {
            throw PackageError("Package snapshot import indices are not contiguous.");
        }
        (void)resolve_package_index(
            package.imports[index].package_index,
            package.summary.import_count,
            package.summary.export_count);
    }
    for (std::uint32_t index = 0u; index < package.exports.size(); ++index) {
        const auto& item = package.exports[index];
        if (item.index != index) {
            throw PackageError("Package snapshot export indices are not contiguous.");
        }
        (void)resolve_package_index(
            item.class_index, package.summary.import_count, package.summary.export_count);
        (void)resolve_package_index(
            item.super_index, package.summary.import_count, package.summary.export_count);
        (void)resolve_package_index(
            item.package_index, package.summary.import_count, package.summary.export_count);
        (void)resolve_package_index(
            item.archetype, package.summary.import_count, package.summary.export_count);
    }
    packages_.push_back(std::move(package));
}

const PackageSnapshot* PackageCatalog::find_package(
    const std::string& package_id) const {
    const auto wanted = canonical_name(package_id);
    const auto found = std::find_if(
        packages_.begin(), packages_.end(),
        [&wanted](const PackageSnapshot& package) {
            return canonical_name(package.package_id) == wanted;
        });
    return found == packages_.end() ? nullptr : &*found;
}

std::vector<ImportResolution> PackageCatalog::resolve_imports(
    const std::string& source_package_id) const {
    const auto* source = find_package(source_package_id);
    if (source == nullptr) {
        throw PackageError("Source package is not registered in the package catalog.");
    }

    std::vector<ImportResolution> resolutions;
    resolutions.reserve(source->imports.size());

    for (std::uint32_t import_index = 0u;
         import_index < source->imports.size(); ++import_index) {
        ImportResolution resolution;
        resolution.import_index = import_index;

        std::string root_package_name;
        std::vector<ObjectPathSegment> object_path;
        const auto path_status = build_import_path(
            *source, import_index, root_package_name, object_path);
        if (path_status != ImportResolutionStatus::ResolvedExport) {
            resolution.status = path_status;
            resolutions.push_back(std::move(resolution));
            continue;
        }

        resolution.root_package_id = root_package_name;
        resolution.object_path = object_path;
        const auto* root_package = find_package(root_package_name);
        if (root_package == nullptr) {
            resolution.status = ImportResolutionStatus::MissingPackage;
            resolution.target_package_id = root_package_name;
            resolutions.push_back(std::move(resolution));
            continue;
        }

        // Normalize the namespace root to the registered package identity so
        // aggregate owner comparisons are not affected by import-name casing.
        resolution.root_package_id = root_package->package_id;
        // Preserve the previous package-root fallback for unresolved children.
        resolution.target_package_id = root_package->package_id;
        if (object_path.empty()) {
            resolution.status = ImportResolutionStatus::PackageRoot;
            resolutions.push_back(std::move(resolution));
            continue;
        }

        std::int32_t match = -1;
        const PackageSnapshot* match_owner = nullptr;
        bool ambiguous = false;
        bool unsupported_outer = false;
        bool invalid_outer_chain = false;
        const auto& requested_leaf = object_path.back();

        // An imported object's namespace root and its physical export owner
        // are not necessarily the same package. Scan every registered package
        // and compare the complete, version-bounded outer path.
        for (const auto& candidate_package : packages_) {
            for (std::uint32_t export_index = 0u;
                 export_index < candidate_package.exports.size(); ++export_index) {
                const auto& candidate_export = candidate_package.exports[export_index];
                const ObjectPathSegment candidate_leaf{
                    candidate_export.object_name, candidate_export.object_name_number};
                const bool leaf_matches = same_segment(candidate_leaf, requested_leaf);
                if (!leaf_matches) {
                    continue;
                }

                std::string candidate_root;
                std::vector<ObjectPathSegment> candidate_path;
                const auto candidate_status = build_export_path(
                    candidate_package, export_index, candidate_root, candidate_path);
                if (candidate_status == ImportResolutionStatus::ResolvedExport) {
                    if (!leaf_matches ||
                        canonical_name(candidate_root) != canonical_name(root_package_name) ||
                        !same_path(candidate_path, object_path)) {
                        continue;
                    }
                    if (match_owner != nullptr) {
                        ambiguous = true;
                        break;
                    }
                    if (export_index > static_cast<std::uint32_t>(
                            std::numeric_limits<std::int32_t>::max())) {
                        throw PackageError(
                            "Resolved export index exceeds the catalog result range.");
                    }
                    match_owner = &candidate_package;
                    match = static_cast<std::int32_t>(export_index);
                    continue;
                }

                // A malformed/unresolved export with the same terminal name
                // could hide a second owner. Do not claim uniqueness when its
                // root is unknown or it belongs to the requested namespace.
                const bool root_could_match =
                    candidate_root.empty() ||
                    canonical_name(candidate_root) == canonical_name(root_package_name);
                if (root_could_match &&
                    candidate_status == ImportResolutionStatus::UnsupportedOuterReference) {
                    unsupported_outer = true;
                } else if (root_could_match &&
                           candidate_status == ImportResolutionStatus::InvalidOuterChain) {
                    invalid_outer_chain = true;
                }
            }
            if (ambiguous) {
                break;
            }
        }

        if (ambiguous) {
            resolution.status = ImportResolutionStatus::AmbiguousExport;
        } else if (invalid_outer_chain) {
            resolution.status = ImportResolutionStatus::InvalidOuterChain;
        } else if (unsupported_outer) {
            resolution.status = ImportResolutionStatus::UnsupportedOuterReference;
        } else if (match_owner == nullptr) {
            resolution.status = ImportResolutionStatus::MissingExport;
        } else {
            resolution.status = ImportResolutionStatus::ResolvedExport;
            resolution.target_package_id = match_owner->package_id;
            resolution.target_export_index = match;
        }
        resolutions.push_back(std::move(resolution));
    }

    return resolutions;
}


std::vector<ExportArchetypeResolution>
PackageCatalog::resolve_export_archetypes(
    const std::string& source_package_id) const {
    const auto* source = find_package(source_package_id);
    if (source == nullptr) {
        throw PackageError("Source package is not registered in the package catalog.");
    }

    // One import-table resolution pass is shared by all exports in this package.
    const auto import_resolutions = resolve_imports(source_package_id);

    const auto map_import_status = [](ImportResolutionStatus status) {
        switch (status) {
            case ImportResolutionStatus::ResolvedExport:
                return ExportArchetypeStatus::ResolvedExport;
            case ImportResolutionStatus::MissingPackage:
                return ExportArchetypeStatus::MissingPackage;
            case ImportResolutionStatus::MissingExport:
            case ImportResolutionStatus::PackageRoot:
                return ExportArchetypeStatus::MissingExport;
            case ImportResolutionStatus::InvalidOuterChain:
                return ExportArchetypeStatus::InvalidReference;
            case ImportResolutionStatus::UnsupportedOuterReference:
                return ExportArchetypeStatus::UnsupportedOuterReference;
            case ImportResolutionStatus::AmbiguousExport:
                return ExportArchetypeStatus::AmbiguousExport;
        }
        return ExportArchetypeStatus::InvalidReference;
    };

    std::vector<ExportArchetypeResolution> result;
    result.reserve(source->exports.size());
    for (std::uint32_t source_index = 0u;
         source_index < source->exports.size(); ++source_index) {
        ExportArchetypeResolution resolution;
        resolution.source_export_index = source_index;
        const auto raw_reference = source->exports[source_index].archetype;

        if (raw_reference == 0) {
            resolution.status = ExportArchetypeStatus::NullReference;
            result.push_back(std::move(resolution));
            continue;
        }

        if (raw_reference > 0) {
            const auto one_based = static_cast<std::uint32_t>(raw_reference);
            if (one_based == 0u || one_based > source->exports.size()) {
                resolution.status = ExportArchetypeStatus::InvalidReference;
                result.push_back(std::move(resolution));
                continue;
            }
            resolution.status = ExportArchetypeStatus::ResolvedExport;
            resolution.root_package_id = source->package_id;
            resolution.target_package_id = source->package_id;
            resolution.target_export_index =
                static_cast<std::int32_t>(one_based - 1u);
            result.push_back(std::move(resolution));
            continue;
        }

        // Widen before negation so INT32_MIN cannot overflow.
        const auto one_based_import = static_cast<std::uint64_t>(
            -static_cast<std::int64_t>(raw_reference));
        if (one_based_import == 0u || one_based_import > import_resolutions.size()) {
            resolution.status = ExportArchetypeStatus::InvalidReference;
            result.push_back(std::move(resolution));
            continue;
        }

        const auto& imported =
            import_resolutions[static_cast<std::size_t>(one_based_import - 1u)];
        resolution.root_package_id = imported.root_package_id;
        resolution.target_package_id = imported.target_package_id;
        resolution.target_export_index = imported.target_export_index;

        if (imported.status != ImportResolutionStatus::ResolvedExport) {
            resolution.status = map_import_status(imported.status);
            result.push_back(std::move(resolution));
            continue;
        }
        if (imported.target_export_index < 0) {
            resolution.status = ExportArchetypeStatus::InvalidReference;
            result.push_back(std::move(resolution));
            continue;
        }

        const auto* target = find_package(imported.target_package_id);
        if (target == nullptr) {
            resolution.status = ExportArchetypeStatus::MissingPackage;
            result.push_back(std::move(resolution));
            continue;
        }
        const auto target_index =
            static_cast<std::uint32_t>(imported.target_export_index);
        if (target_index >= target->exports.size()) {
            resolution.status = ExportArchetypeStatus::MissingExport;
            result.push_back(std::move(resolution));
            continue;
        }

        resolution.status = ExportArchetypeStatus::ResolvedExport;
        result.push_back(std::move(resolution));
    }
    return result;
}

std::vector<ExportArchetypeChain>
PackageCatalog::resolve_export_archetype_chains(
    const std::string& source_package_id) const {
    const auto* source = find_package(source_package_id);
    if (source == nullptr) {
        throw PackageError("Source package is not registered in the package catalog.");
    }

    struct ResolvedReference {
        const PackageSnapshot* package{};
        std::uint32_t export_index{};
        ArchetypeChainStatus status{ArchetypeChainStatus::InvalidReference};
        bool resolved{};
        bool is_null{};
    };

    std::unordered_map<std::string, std::vector<ImportResolution>> import_cache;
    const auto imports_for = [this, &import_cache](
        const std::string& package_id) -> const std::vector<ImportResolution>& {
        const auto key = canonical_name(package_id);
        auto found = import_cache.find(key);
        if (found == import_cache.end()) {
            found = import_cache.emplace(key, resolve_imports(package_id)).first;
        }
        return found->second;
    };

    const auto map_import_status = [](ImportResolutionStatus status) {
        switch (status) {
            case ImportResolutionStatus::ResolvedExport:
                return ArchetypeChainStatus::Complete;
            case ImportResolutionStatus::MissingPackage:
                return ArchetypeChainStatus::MissingPackage;
            case ImportResolutionStatus::MissingExport:
            case ImportResolutionStatus::PackageRoot:
                return ArchetypeChainStatus::MissingExport;
            case ImportResolutionStatus::InvalidOuterChain:
                return ArchetypeChainStatus::InvalidReference;
            case ImportResolutionStatus::UnsupportedOuterReference:
                return ArchetypeChainStatus::UnsupportedOuterReference;
            case ImportResolutionStatus::AmbiguousExport:
                return ArchetypeChainStatus::AmbiguousExport;
        }
        return ArchetypeChainStatus::InvalidReference;
    };

    const auto resolve_reference = [this, &imports_for, &map_import_status](
        const PackageSnapshot& owner, std::int32_t raw_reference) {
        ResolvedReference result;
        if (raw_reference == 0) {
            result.status = ArchetypeChainStatus::NullReference;
            result.is_null = true;
            return result;
        }
        if (raw_reference > 0) {
            const auto one_based = static_cast<std::uint32_t>(raw_reference);
            if (one_based > owner.exports.size()) {
                result.status = ArchetypeChainStatus::InvalidReference;
                return result;
            }
            result.package = &owner;
            result.export_index = one_based - 1u;
            result.status = ArchetypeChainStatus::Complete;
            result.resolved = true;
            return result;
        }

        // Widen before negation so INT32_MIN is handled without signed overflow.
        const auto one_based = static_cast<std::uint64_t>(
            -static_cast<std::int64_t>(raw_reference));
        if (one_based == 0u || one_based > owner.imports.size()) {
            result.status = ArchetypeChainStatus::InvalidReference;
            return result;
        }
        const auto& imports = imports_for(owner.package_id);
        const auto import_index = static_cast<std::size_t>(one_based - 1u);
        if (import_index >= imports.size()) {
            result.status = ArchetypeChainStatus::InvalidReference;
            return result;
        }
        const auto& imported = imports[import_index];
        if (imported.status != ImportResolutionStatus::ResolvedExport) {
            result.status = map_import_status(imported.status);
            return result;
        }
        if (imported.target_export_index < 0) {
            result.status = ArchetypeChainStatus::InvalidReference;
            return result;
        }
        const auto* target = find_package(imported.target_package_id);
        if (target == nullptr) {
            result.status = ArchetypeChainStatus::MissingPackage;
            return result;
        }
        const auto target_index =
            static_cast<std::uint32_t>(imported.target_export_index);
        if (target_index >= target->exports.size()) {
            result.status = ArchetypeChainStatus::MissingExport;
            return result;
        }
        result.package = target;
        result.export_index = target_index;
        result.status = ArchetypeChainStatus::Complete;
        result.resolved = true;
        return result;
    };

    std::size_t maximum_depth = 1u;
    for (const auto& package : packages_) {
        maximum_depth += package.exports.size();
    }

    std::vector<ExportArchetypeChain> result;
    result.reserve(source->exports.size());
    for (std::uint32_t source_index = 0u;
         source_index < source->exports.size(); ++source_index) {
        ExportArchetypeChain chain;
        chain.source_export_index = source_index;
        auto current = resolve_reference(
            *source, source->exports[source_index].archetype);
        if (current.is_null) {
            chain.status = ArchetypeChainStatus::NullReference;
            result.push_back(std::move(chain));
            continue;
        }
        if (!current.resolved) {
            chain.status = current.status;
            result.push_back(std::move(chain));
            continue;
        }

        std::unordered_set<std::string> visited;
        bool completed = false;
        for (std::size_t depth = 0u; depth < maximum_depth; ++depth) {
            const auto identity =
                canonical_name(current.package->package_id) + "#" +
                std::to_string(current.export_index);
            if (!visited.insert(identity).second) {
                chain.status = ArchetypeChainStatus::Cycle;
                completed = true;
                break;
            }

            const auto& target_export =
                current.package->exports[current.export_index];
            chain.chain.push_back(ArchetypeChainEntry{
                current.package->package_id,
                current.export_index,
                target_export.object_name});

            current = resolve_reference(
                *current.package, target_export.archetype);
            if (current.is_null) {
                chain.status = ArchetypeChainStatus::Complete;
                completed = true;
                break;
            }
            if (!current.resolved) {
                chain.status = current.status;
                completed = true;
                break;
            }
        }
        if (!completed) {
            chain.status = ArchetypeChainStatus::Cycle;
        }
        result.push_back(std::move(chain));
    }
    return result;
}

std::vector<ExportClassHierarchy>
PackageCatalog::resolve_export_class_hierarchies(
    const std::string& source_package_id) const {
    const auto* source = find_package(source_package_id);
    if (source == nullptr) {
        throw PackageError("Source package is not registered in the package catalog.");
    }

    struct ResolvedExportReference {
        const PackageSnapshot* package{};
        std::uint32_t export_index{};
        ClassHierarchyStatus status{ClassHierarchyStatus::InvalidReference};
        bool resolved{};
        bool is_null{};
    };

    std::unordered_map<std::string, std::vector<ImportResolution>> import_cache;
    const auto import_resolutions_for =
        [this, &import_cache](const std::string& package_id)
            -> const std::vector<ImportResolution>& {
        const auto key = canonical_name(package_id);
        auto found = import_cache.find(key);
        if (found == import_cache.end()) {
            auto values = resolve_imports(package_id);
            found = import_cache.emplace(key, std::move(values)).first;
        }
        return found->second;
    };

    const auto map_import_status = [](ImportResolutionStatus status) {
        switch (status) {
            case ImportResolutionStatus::ResolvedExport:
                return ClassHierarchyStatus::Complete;
            case ImportResolutionStatus::MissingPackage:
                return ClassHierarchyStatus::MissingPackage;
            case ImportResolutionStatus::MissingExport:
            case ImportResolutionStatus::PackageRoot:
                return ClassHierarchyStatus::MissingExport;
            case ImportResolutionStatus::InvalidOuterChain:
                return ClassHierarchyStatus::InvalidReference;
            case ImportResolutionStatus::UnsupportedOuterReference:
                return ClassHierarchyStatus::UnsupportedOuterReference;
            case ImportResolutionStatus::AmbiguousExport:
                return ClassHierarchyStatus::AmbiguousExport;
        }
        return ClassHierarchyStatus::InvalidReference;
    };

    const auto resolve_export_reference =
        [this, &import_resolutions_for, &map_import_status](const PackageSnapshot& owner,
                                        std::int32_t raw_reference) {
        ResolvedExportReference result;
        if (raw_reference == 0) {
            result.status = ClassHierarchyStatus::NullClassReference;
            result.is_null = true;
            return result;
        }

        if (raw_reference > 0) {
            const auto one_based = static_cast<std::uint32_t>(raw_reference);
            if (one_based == 0u || one_based > owner.exports.size()) {
                result.status = ClassHierarchyStatus::InvalidReference;
                return result;
            }
            result.package = &owner;
            result.export_index = one_based - 1u;
            result.status = ClassHierarchyStatus::Complete;
            result.resolved = true;
            return result;
        }

        const auto one_based = static_cast<std::uint64_t>(
            -static_cast<std::int64_t>(raw_reference));
        if (one_based == 0u || one_based > owner.imports.size()) {
            result.status = ClassHierarchyStatus::InvalidReference;
            return result;
        }
        const auto import_index = static_cast<std::size_t>(one_based - 1u);
        const auto& imports = import_resolutions_for(owner.package_id);
        if (import_index >= imports.size()) {
            result.status = ClassHierarchyStatus::InvalidReference;
            return result;
        }

        const auto& imported = imports[import_index];
        if (imported.status != ImportResolutionStatus::ResolvedExport) {
            result.status = map_import_status(imported.status);
            return result;
        }
        if (imported.target_export_index < 0) {
            result.status = ClassHierarchyStatus::InvalidReference;
            return result;
        }
        const auto* target = find_package(imported.target_package_id);
        if (target == nullptr) {
            result.status = ClassHierarchyStatus::MissingPackage;
            return result;
        }
        const auto target_index =
            static_cast<std::uint32_t>(imported.target_export_index);
        if (target_index >= target->exports.size()) {
            result.status = ClassHierarchyStatus::MissingExport;
            return result;
        }

        result.package = target;
        result.export_index = target_index;
        result.status = ClassHierarchyStatus::Complete;
        result.resolved = true;
        return result;
    };

    std::size_t maximum_depth = 1u;
    for (const auto& package : packages_) {
        maximum_depth += package.exports.size();
    }

    std::vector<ExportClassHierarchy> result;
    result.reserve(source->exports.size());
    for (std::uint32_t source_index = 0u;
         source_index < source->exports.size(); ++source_index) {
        ExportClassHierarchy hierarchy;
        hierarchy.source_export_index = source_index;

        auto current = resolve_export_reference(
            *source, source->exports[source_index].class_index);
        if (current.is_null) {
            hierarchy.status = ClassHierarchyStatus::NullClassReference;
            result.push_back(std::move(hierarchy));
            continue;
        }
        if (!current.resolved) {
            hierarchy.status = current.status;
            result.push_back(std::move(hierarchy));
            continue;
        }

        std::unordered_set<std::string> visited;
        bool completed = false;
        for (std::size_t depth = 0u; depth < maximum_depth; ++depth) {
            const auto identity =
                canonical_name(current.package->package_id) + "#" +
                std::to_string(current.export_index);
            if (!visited.insert(identity).second) {
                hierarchy.status = ClassHierarchyStatus::InheritanceCycle;
                completed = true;
                break;
            }

            const auto& class_export = current.package->exports[current.export_index];
            hierarchy.classes.push_back(ClassHierarchyEntry{
                current.package->package_id,
                current.export_index,
                class_export.object_name});

            if (class_export.super_index == 0) {
                hierarchy.status = ClassHierarchyStatus::Complete;
                completed = true;
                break;
            }

            current = resolve_export_reference(
                *current.package, class_export.super_index);
            if (!current.resolved) {
                hierarchy.status = current.status;
                completed = true;
                break;
            }
        }

        if (!completed) {
            hierarchy.status = ClassHierarchyStatus::InheritanceCycle;
        }
        result.push_back(std::move(hierarchy));
    }

    return result;
}

std::vector<ExportReflectionKind> classify_export_reflection_kinds(
    const std::vector<ExportClassHierarchy>& hierarchies) {
    std::vector<ExportReflectionKind> result;
    result.reserve(hierarchies.size());

    const auto contains_class_name = [](const ExportClassHierarchy& hierarchy,
                                        const char* wanted) {
        const auto canonical_wanted = canonical_name(wanted);
        return std::any_of(
            hierarchy.classes.begin(), hierarchy.classes.end(),
            [&canonical_wanted](const ClassHierarchyEntry& entry) {
                return canonical_name(entry.object_name) == canonical_wanted;
            });
    };

    for (std::size_t index = 0u; index < hierarchies.size(); ++index) {
        const auto& hierarchy = hierarchies[index];
        if (hierarchy.source_export_index != index) {
            throw PackageError(
                "Reflection-kind input is not aligned with source export indices.");
        }

        ReflectionObjectKind kind = ReflectionObjectKind::Unresolved;
        if (hierarchy.status == ClassHierarchyStatus::Complete) {
            if (hierarchy.classes.empty()) {
                throw PackageError(
                    "A complete class hierarchy cannot classify an empty class chain.");
            }
            // Prefer the most-derived reflected kind before its generic bases:
            // UClass/UScriptStruct/UFunction chains can also contain Struct.
            if (contains_class_name(hierarchy, "Class")) {
                kind = ReflectionObjectKind::Class;
            } else if (contains_class_name(hierarchy, "Enum")) {
                kind = ReflectionObjectKind::Enum;
            } else if (contains_class_name(hierarchy, "ScriptStruct")) {
                kind = ReflectionObjectKind::ScriptStruct;
            } else if (contains_class_name(hierarchy, "Function")) {
                kind = ReflectionObjectKind::Function;
            } else if (contains_class_name(hierarchy, "Struct")) {
                kind = ReflectionObjectKind::Struct;
            } else if (contains_class_name(hierarchy, "Property")) {
                kind = ReflectionObjectKind::Property;
            } else {
                kind = ReflectionObjectKind::OtherResolved;
            }
        }

        result.push_back(ExportReflectionKind{
            hierarchy.source_export_index, kind});
    }
    return result;
}

std::vector<TaggedPropertyReferenceResolution>
PackageCatalog::resolve_tagged_property_references(
    const std::string& source_package_id,
    const PackageObjectGraph& graph) const {
    const auto* source = find_package(source_package_id);
    if (source == nullptr) {
        throw PackageError("Source package is not registered in the package catalog.");
    }
    if (graph.import_node_count != source->imports.size() ||
        graph.export_node_count != source->exports.size()) {
        throw PackageError("Object graph dimensions do not match the source package tables.");
    }

    // Resolve the source package's import table once; ObjectProperty and
    // ClassProperty references can point to the same imported object.
    const auto import_resolutions = resolve_imports(source_package_id);
    std::vector<TaggedPropertyReferenceResolution> result;

    for (const auto& edge : graph.edges) {
        if (edge.relation != PackageObjectRelation::TaggedPropertyReference &&
            edge.relation != PackageObjectRelation::TaggedClassPropertyReference) {
            continue;
        }
        if (edge.source.kind != PackageObjectKind::Export ||
            edge.source.index >= source->exports.size()) {
            throw PackageError("Tagged property reference edge has an invalid source export.");
        }
        if (edge.target.kind == PackageObjectKind::Null) {
            throw PackageError("Null tagged-property references must not be stored as graph edges.");
        }
        if (edge.property_array_index < 0) {
            throw PackageError("Tagged property reference edge has a negative array index.");
        }

        TaggedPropertyReferenceResolution resolution;
        resolution.source_export_index = edge.source.index;
        resolution.relation = edge.relation;
        resolution.property_name = edge.property_name;
        resolution.property_array_index = edge.property_array_index;
        resolution.target_kind = edge.target.kind;

        if (edge.target.kind == PackageObjectKind::Export) {
            if (edge.target.index >= source->exports.size()) {
                throw PackageError("Tagged property reference edge points past the source export table.");
            }
            if (edge.target.index > static_cast<std::uint32_t>(
                    std::numeric_limits<std::int32_t>::max())) {
                throw PackageError("Local tagged-property export index exceeds the catalog result range.");
            }
            resolution.status = ImportResolutionStatus::ResolvedExport;
            resolution.root_package_id = source->package_id;
            resolution.target_package_id = source->package_id;
            resolution.target_export_index =
                static_cast<std::int32_t>(edge.target.index);
        } else if (edge.target.kind == PackageObjectKind::Import) {
            if (edge.target.index >= import_resolutions.size()) {
                throw PackageError("Tagged property reference edge points past the source import table.");
            }
            const auto& imported = import_resolutions[edge.target.index];
            resolution.status = imported.status;
            resolution.root_package_id = imported.root_package_id;
            resolution.target_package_id = imported.target_package_id;
            resolution.target_export_index = imported.target_export_index;
        } else {
            throw PackageError("Tagged property reference edge has an unknown target kind.");
        }
        result.push_back(std::move(resolution));
    }
    return result;
}

}  // namespace outlast::ue3
