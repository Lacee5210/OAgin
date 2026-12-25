#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>
#include <variant>
#include <vector>

namespace outlast::ue3 {

enum class CompressionMethod : std::uint32_t {
    Zlib = 1,
    Lzo1x = 2,
    Lzx = 4
};

class PackageError final : public std::runtime_error {
public:
    using std::runtime_error::runtime_error;
};

struct CompressedBlock {
    std::uint32_t compressed_size{};
    std::uint32_t uncompressed_size{};
    std::uint64_t physical_offset{};
};

struct CompressedChunk {
    std::uint32_t uncompressed_offset{};
    std::uint32_t uncompressed_size{};
    std::uint32_t physical_offset{};
    std::uint32_t physical_size{};
    std::uint32_t block_size{};
    std::vector<CompressedBlock> blocks;
};

struct PackageSummary {
    std::uint16_t file_version{};
    std::uint16_t licensee_version{};
    std::uint32_t header_size{};
    std::string package_group;
    std::uint32_t package_flags{};
    std::uint32_t name_count{};
    std::uint32_t name_offset{};
    std::uint32_t export_count{};
    std::uint32_t export_offset{};
    std::uint32_t import_count{};
    std::uint32_t import_offset{};
    std::uint32_t depends_offset{};
    std::uint32_t compression_flags{};
    std::uint32_t engine_version{};
    std::uint32_t cooker_version{};
    std::uint32_t u3_unk60{};
    std::vector<CompressedChunk> chunks;
};

struct NameEntry {
    std::uint32_t index{};
    std::string value;
    std::uint64_t flags{};
};

struct ImportEntry {
    std::uint32_t index{};
    std::string class_package;
    std::int32_t class_package_number{};
    std::string class_name;
    std::int32_t class_name_number{};
    std::int32_t package_index{};
    std::string object_name;
    std::int32_t object_name_number{};
};

struct ExportEntry {
    std::uint32_t index{};
    std::int32_t class_index{};
    std::int32_t super_index{};
    std::int32_t package_index{};
    std::string object_name;
    std::int32_t object_name_number{};
    std::int32_t archetype{};
    std::uint32_t object_flags{};
    std::uint32_t object_flags2{};
    std::int32_t serial_size{};
    std::int32_t serial_offset{};
    std::uint32_t export_flags{};
    std::vector<std::int32_t> net_object_counts;
    std::array<std::uint8_t, 16> package_guid{};
    std::int32_t u3_unk6c{};
};

struct DependencyEntry {
    std::uint32_t export_index{};
    std::vector<std::int32_t> package_indices;
};

struct DependencyTable {
    std::vector<DependencyEntry> entries;
    std::uint32_t bytes_consumed{};
    std::uint32_t trailing_header_bytes{};
};

struct BlockVerification {
    std::uint32_t verified_block_count{};
    std::uint64_t verified_uncompressed_bytes{};
};

struct PropertyNameValue {
    std::uint32_t index{};
    std::int32_t number{};
    // Base string resolved from the package name table. The numeric suffix
    // remains separate because UE3 FName numbering is not flattened here.
    std::string resolved_name;
};
struct PropertyByteEnumValue {
    std::string enum_name;
    std::int32_t enum_name_number{};
    std::uint8_t value{};
};
struct PropertyObjectReference { std::int32_t package_index{}; };
struct PropertyClassReference { std::int32_t package_index{}; };
// Explicitly verified UE3 primitive structs. Unknown or differently-sized structs
// remain opaque in TaggedProperty::value_bytes.
struct PropertyVector3 { float x{}; float y{}; float z{}; };
struct PropertyRotator { std::int32_t pitch{}; std::int32_t yaw{}; std::int32_t roll{}; };
using TaggedPropertyValue = std::variant<
    std::monostate, bool, std::int32_t, std::uint32_t, std::int64_t,
    std::uint64_t, float, double, std::uint8_t, PropertyNameValue, PropertyByteEnumValue,
    PropertyObjectReference, PropertyClassReference, PropertyVector3, PropertyRotator, std::string>;

struct TaggedProperty {
    // Absolute logical-package offsets (after UE3 chunk decompression).
    // tag_offset includes the property-name FName; value_offset points to
    // DataSize bytes after all version-gated tag metadata (StructName,
    // BoolValue, ByteProperty enum FName, etc.).
    std::uint64_t tag_offset{};
    std::uint32_t tag_header_size{};
    std::uint64_t value_offset{};
    std::string name;
    std::int32_t name_number{};
    std::string type;
    std::int32_t type_number{};
    std::int32_t data_size{};
    std::int32_t array_index{};
    std::string struct_name;
    std::int32_t struct_name_number{};
    std::string enum_name;
    std::int32_t enum_name_number{};
    bool has_bool_value{};
    std::uint32_t bool_value{};
    // Known primitives are decoded without discarding the original bytes.
    // Unknown/compound types remain std::monostate and keep value_bytes intact.
    TaggedPropertyValue decoded_value;
    std::vector<std::uint8_t> value_bytes;
};

struct TaggedPropertyBlock {
    // Absolute logical-package range of the export serial payload.
    std::uint64_t serial_offset{};
    std::uint32_t serial_size{};
    // Non-zero only when returned by the diagnostic prefix-offset parser.
    std::uint32_t serial_prefix_bytes{};
    std::uint64_t terminator_offset{};
    std::uint64_t native_tail_offset{};
    std::vector<TaggedProperty> properties;
    std::uint32_t bytes_consumed{};
    std::vector<std::uint8_t> trailing_native_bytes;
};


struct TaggedPropertyPrefixCandidate {
    std::uint32_t prefix_bytes{};
    std::uint32_t property_count{};
    std::uint32_t trailing_native_bytes{};
};

class PackageReader final {
public:
    explicit PackageReader(std::filesystem::path path);

    const PackageSummary& summary() const noexcept { return summary_; }
    const std::filesystem::path& path() const noexcept { return path_; }

    // Reads bytes from the UE3 logical (uncompressed) package address space.
    // The source package is always opened read-only.
    std::vector<std::uint8_t> read_at(std::uint64_t offset, std::size_t size) const;

    std::vector<NameEntry> read_name_table() const;
    std::vector<ImportEntry> read_import_table(
        const std::vector<NameEntry>& names) const;
    std::vector<ExportEntry> read_export_table(
        const std::vector<NameEntry>& names) const;
    DependencyTable read_dependency_table() const;
    TaggedPropertyBlock read_tagged_properties(
        const ExportEntry& export_entry,
        const std::vector<NameEntry>& names) const;
    // Diagnostic only: tests 4-byte-aligned prefixes against the full strict
    // tagged-property parser. These candidates are never accepted implicitly.
    std::vector<TaggedPropertyPrefixCandidate> probe_tagged_property_prefixes(
        const ExportEntry& export_entry,
        const std::vector<NameEntry>& names,
        std::uint32_t maximum_prefix_bytes = 64u) const;
    BlockVerification verify_all_blocks() const;

private:
    struct FileState;
    std::filesystem::path path_;
    std::shared_ptr<FileState> file_;
    PackageSummary summary_;
    std::uint64_t physical_size_{};

    void parse_summary();
    TaggedPropertyBlock read_tagged_properties_after_prefix(
        const ExportEntry& export_entry,
        const std::vector<NameEntry>& names,
        std::uint32_t prefix_bytes) const;
    std::vector<std::uint8_t> read_block(
        const CompressedChunk& chunk,
        const CompressedBlock& block) const;
};

}  // namespace outlast::ue3
