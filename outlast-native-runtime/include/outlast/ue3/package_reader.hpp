#pragma once

#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>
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

private:
    struct FileState;
    std::filesystem::path path_;
    std::shared_ptr<FileState> file_;
    PackageSummary summary_;
    std::uint64_t physical_size_{};

    void parse_summary();
    std::vector<std::uint8_t> read_block(
        const CompressedChunk& chunk,
        const CompressedBlock& block) const;
};

}  // namespace outlast::ue3
