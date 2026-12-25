#include "outlast/ue3/package_reader.hpp"
#include "lzokay.hpp"

#include <algorithm>
#include <array>
#include <cstring>
#include <deque>
#include <fstream>
#include <limits>
#include <mutex>
#include <unordered_map>
#include <sstream>
#include <utility>

#include <zlib.h>

namespace outlast::ue3 {
namespace {

constexpr std::uint32_t kPackageTag = 0x9E2A83C1u;
constexpr std::size_t kMaxSummaryBytes = 64u * 1024u;
constexpr std::uint32_t kMaxTableEntries = 1'000'000u;
constexpr std::uint32_t kMaxChunks = 256u;
constexpr std::uint32_t kMaxBlockSize = 4u * 1024u * 1024u;
constexpr std::uint64_t kMaxVirtualSize = 8ull * 1024ull * 1024ull * 1024ull;
constexpr std::size_t kMaxReadBytes = 64u * 1024u * 1024u;
constexpr std::uint32_t kImportEntrySize = 28u;
constexpr std::uint32_t kMaxStringChars = 16'384u;
constexpr std::uint32_t kMaxNetObjectCounts = 4096u;
constexpr std::uint16_t kOutlastPackageVersion = 868u;
constexpr std::uint16_t kOutlastLicenseeVersion = 3u;
constexpr std::uint16_t kOutlastAdminPackageVersion = 860u;
constexpr std::uint16_t kOutlastAdminLicenseeVersion = 2u;

bool is_supported_outlast_dialect(std::uint16_t file_version,
                                  std::uint16_t licensee_version) noexcept {
    return (file_version == kOutlastPackageVersion &&
            licensee_version == kOutlastLicenseeVersion) ||
           (file_version == kOutlastAdminPackageVersion &&
            licensee_version == kOutlastAdminLicenseeVersion);
}

std::uint16_t u16_at(const std::vector<std::uint8_t>& bytes, std::size_t offset) {
    if (offset > bytes.size() || bytes.size() - offset < 2u) {
        throw PackageError("Truncated 16-bit package field.");
    }
    return static_cast<std::uint16_t>(
        static_cast<std::uint16_t>(bytes[offset]) |
        (static_cast<std::uint16_t>(bytes[offset + 1u]) << 8u));
}

std::uint32_t u32_at(const std::vector<std::uint8_t>& bytes, std::size_t offset) {
    if (offset > bytes.size() || bytes.size() - offset < 4u) {
        throw PackageError("Truncated 32-bit package field.");
    }
    return static_cast<std::uint32_t>(bytes[offset]) |
           (static_cast<std::uint32_t>(bytes[offset + 1u]) << 8u) |
           (static_cast<std::uint32_t>(bytes[offset + 2u]) << 16u) |
           (static_cast<std::uint32_t>(bytes[offset + 3u]) << 24u);
}

std::int32_t i32_at(const std::vector<std::uint8_t>& bytes, std::size_t offset) {
    return static_cast<std::int32_t>(u32_at(bytes, offset));
}

std::uint64_t u64_at(const std::vector<std::uint8_t>& bytes, std::size_t offset) {
    if (offset > bytes.size() || bytes.size() - offset < 8u) {
        throw PackageError("Truncated 64-bit package field.");
    }
    std::uint64_t value = 0;
    for (unsigned int i = 0; i < 8u; ++i) {
        value |= static_cast<std::uint64_t>(bytes[offset + i]) << (8u * i);
    }
    return value;
}

float f32_at(const std::vector<std::uint8_t>& bytes, std::size_t offset) {
    const auto bits = u32_at(bytes, offset);
    float value{};
    static_assert(sizeof(value) == sizeof(bits), "UE3 binary32 requires a 32-bit float.");
    static_assert(std::numeric_limits<float>::is_iec559, "UE3 binary32 requires IEEE-754.");
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

void read_exact(std::ifstream& stream, std::uint64_t offset,
                std::uint8_t* destination, std::size_t size,
                const char* label) {
    if (offset > static_cast<std::uint64_t>(std::numeric_limits<std::streamoff>::max()) ||
        size > static_cast<std::size_t>(std::numeric_limits<std::streamsize>::max())) {
        throw PackageError(std::string("Out-of-range file read for ") + label + ".");
    }
    stream.clear();
    stream.seekg(static_cast<std::streamoff>(offset), std::ios::beg);
    if (!stream) {
        throw PackageError(std::string("Could not seek to ") + label + ".");
    }
    if (size == 0u) {
        return;
    }
    stream.read(reinterpret_cast<char*>(destination), static_cast<std::streamsize>(size));
    if (stream.gcount() != static_cast<std::streamsize>(size)) {
        throw PackageError(std::string("Truncated ") + label + ".");
    }
}

std::vector<std::uint8_t> read_file_range(const std::filesystem::path& path,
                                          std::uint64_t offset, std::size_t size,
                                          const char* label) {
    std::vector<std::uint8_t> result(size);
    std::ifstream stream(path, std::ios::binary);
    if (!stream) {
        throw PackageError("Could not open UE3 package for read-only access.");
    }
    read_exact(stream, offset, result.data(), size, label);
    return result;
}

class Cursor final {
public:
    Cursor(const std::vector<std::uint8_t>& bytes, std::size_t offset)
        : bytes_(bytes), offset_(offset) {}

    std::uint32_t u32(const char* label) {
        const auto value = u32_at(bytes_, offset_);
        offset_ += 4u;
        (void)label;
        return value;
    }

    std::int32_t i32(const char* label) {
        const auto value = i32_at(bytes_, offset_);
        offset_ += 4u;
        (void)label;
        return value;
    }

    std::vector<std::uint8_t> take(std::size_t size, const char* label) {
        if (offset_ > bytes_.size() || size > bytes_.size() - offset_) {
            throw PackageError(std::string("Truncated UE3 summary at ") + label + ".");
        }
        std::vector<std::uint8_t> value(bytes_.begin() + static_cast<std::ptrdiff_t>(offset_),
                                        bytes_.begin() + static_cast<std::ptrdiff_t>(offset_ + size));
        offset_ += size;
        return value;
    }

    std::string fstring(const char* label) {
        const std::int32_t length = i32(label);
        if (length == 0) {
            return {};
        }
        if (length == std::numeric_limits<std::int32_t>::min() ||
            static_cast<std::uint32_t>(length < 0 ? -length : length) > kMaxStringChars) {
            throw PackageError(std::string("Unreasonable FString length at ") + label + ".");
        }
        if (length > 0) {
            auto raw = take(static_cast<std::size_t>(length), label);
            if (raw.empty() || raw.back() != 0u) {
                throw PackageError(std::string("FString lacks ANSI terminator at ") + label + ".");
            }
            return std::string(raw.begin(), raw.end() - 1);
        }

        const std::size_t units = static_cast<std::size_t>(-length);
        auto raw = take(units * 2u, label);
        if (raw.size() < 2u || raw[raw.size() - 1u] != 0u || raw[raw.size() - 2u] != 0u) {
            throw PackageError(std::string("FString lacks UTF-16 terminator at ") + label + ".");
        }
        return utf16_to_utf8(raw);
    }

    std::size_t offset() const noexcept { return offset_; }

private:
    static std::string utf16_to_utf8(const std::vector<std::uint8_t>& raw) {
        std::string result;
        const std::size_t units = raw.size() / 2u;
        for (std::size_t i = 0; i + 1u < units; ++i) {
            std::uint32_t cp = static_cast<std::uint32_t>(raw[i * 2u]) |
                               (static_cast<std::uint32_t>(raw[i * 2u + 1u]) << 8u);
            if (cp >= 0xD800u && cp <= 0xDBFFu) {
                if (i + 2u >= units) {
                    throw PackageError("Invalid UTF-16 surrogate pair in UE3 FString.");
                }
                const std::uint32_t low =
                    static_cast<std::uint32_t>(raw[(i + 1u) * 2u]) |
                    (static_cast<std::uint32_t>(raw[(i + 1u) * 2u + 1u]) << 8u);
                if (low < 0xDC00u || low > 0xDFFFu) {
                    throw PackageError("Invalid UTF-16 low surrogate in UE3 FString.");
                }
                cp = 0x10000u + (((cp - 0xD800u) << 10u) | (low - 0xDC00u));
                ++i;
            } else if (cp >= 0xDC00u && cp <= 0xDFFFu) {
                throw PackageError("Unexpected UTF-16 low surrogate in UE3 FString.");
            }

            if (cp <= 0x7Fu) {
                result.push_back(static_cast<char>(cp));
            } else if (cp <= 0x7FFu) {
                result.push_back(static_cast<char>(0xC0u | (cp >> 6u)));
                result.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
            } else if (cp <= 0xFFFFu) {
                result.push_back(static_cast<char>(0xE0u | (cp >> 12u)));
                result.push_back(static_cast<char>(0x80u | ((cp >> 6u) & 0x3Fu)));
                result.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
            } else {
                result.push_back(static_cast<char>(0xF0u | (cp >> 18u)));
                result.push_back(static_cast<char>(0x80u | ((cp >> 12u) & 0x3Fu)));
                result.push_back(static_cast<char>(0x80u | ((cp >> 6u) & 0x3Fu)));
                result.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
            }
        }
        return result;
    }

    const std::vector<std::uint8_t>& bytes_;
    std::size_t offset_{};
};

std::uint64_t virtual_size(const PackageSummary& summary) {
    std::uint64_t result = 0u;
    for (const auto& chunk : summary.chunks) {
        result = std::max(result,
                          static_cast<std::uint64_t>(chunk.uncompressed_offset) +
                              chunk.uncompressed_size);
    }
    if (result > kMaxVirtualSize) {
        throw PackageError("UE3 virtual package exceeds the configured size limit.");
    }
    return result;
}

void validate_object_reference(std::int32_t value, std::uint32_t import_count,
                               std::uint32_t export_count, const char* label) {
    if (value > 0 && static_cast<std::uint32_t>(value) > export_count) {
        throw PackageError(std::string(label) + " references a non-existent export.");
    }
    if (value < 0 && static_cast<std::uint64_t>(-static_cast<std::int64_t>(value)) > import_count) {
        throw PackageError(std::string(label) + " references a non-existent import.");
    }
}

std::pair<std::uint32_t, std::int32_t> read_fname(const PackageReader& reader,
                                                  std::uint64_t offset,
                                                  std::uint32_t name_count,
                                                  const char* label) {
    const auto bytes = reader.read_at(offset, 8u);
    const auto index = i32_at(bytes, 0u);
    const auto number = i32_at(bytes, 4u);
    if (index < 0 || static_cast<std::uint32_t>(index) >= name_count) {
        throw PackageError(std::string(label) + " references an invalid FName index.");
    }
    if (number < 0) {
        throw PackageError(std::string(label) + " has a negative FName number.");
    }
    return {static_cast<std::uint32_t>(index), number};
}

class PropertyCursor final {
public:
    explicit PropertyCursor(const std::vector<std::uint8_t>& bytes) : bytes_(bytes) {}

    std::uint8_t u8(const char* label) {
        if (offset_ >= bytes_.size()) {
            throw PackageError(std::string("Truncated UE3 property payload at ") + label + ".");
        }
        return bytes_[offset_++];
    }

    std::int32_t i32(const char* label) {
        if (offset_ > bytes_.size() || bytes_.size() - offset_ < 4u) {
            throw PackageError(std::string("Truncated UE3 property payload at ") + label + ".");
        }
        const auto value = i32_at(bytes_, offset_);
        offset_ += 4u;
        return value;
    }

    std::vector<std::uint8_t> take(std::size_t size, const char* label) {
        if (offset_ > bytes_.size() || size > bytes_.size() - offset_) {
            throw PackageError(std::string("UE3 property data exceeds its export serial range at ") +
                               label + ".");
        }
        std::vector<std::uint8_t> value(
            bytes_.begin() + static_cast<std::ptrdiff_t>(offset_),
            bytes_.begin() + static_cast<std::ptrdiff_t>(offset_ + size));
        offset_ += size;
        return value;
    }

    std::size_t offset() const noexcept { return offset_; }
    std::size_t remaining() const noexcept { return bytes_.size() - offset_; }

private:
    const std::vector<std::uint8_t>& bytes_;
    std::size_t offset_{};
};

struct PropertyNameToken {
    std::uint32_t index{};
    std::int32_t number{};
};

PropertyNameToken read_property_fname(PropertyCursor& cursor,
                                       const std::vector<NameEntry>& names,
                                       const char* label) {
    const auto index = cursor.i32(label);
    const auto number = cursor.i32(label);
    if (index < 0 || static_cast<std::size_t>(index) >= names.size()) {
        throw PackageError(std::string(label) + " references an invalid FName index.");
    }
    if (number < 0) {
        throw PackageError(std::string(label) + " contains a negative FName number.");
    }
    return {static_cast<std::uint32_t>(index), number};
}

}  // namespace

struct PackageReader::FileState {
    std::filesystem::path path;
    mutable std::mutex cache_mutex;
    mutable std::unordered_map<std::uint64_t, std::vector<std::uint8_t>> block_cache;
    mutable std::deque<std::uint64_t> block_cache_order;
};

PackageReader::PackageReader(std::filesystem::path path)
    : path_(std::move(path)), file_(std::make_shared<FileState>()) {
    std::error_code error;
    if (!std::filesystem::is_regular_file(path_, error) || error) {
        throw PackageError("UE3 package path is not a readable regular file.");
    }
    physical_size_ = std::filesystem::file_size(path_, error);
    if (error || physical_size_ < 32u) {
        throw PackageError("UE3 package is too small or its size cannot be read.");
    }
    file_->path = path_;
    parse_summary();
}

void PackageReader::parse_summary() {
    const std::size_t prefix_size = static_cast<std::size_t>(
        std::min<std::uint64_t>(physical_size_, kMaxSummaryBytes));
    const auto prefix = read_file_range(path_, 0u, prefix_size, "UE3 summary");
    if (u32_at(prefix, 0u) != kPackageTag) {
        throw PackageError("Input does not have the UE3 package signature 0x9E2A83C1.");
    }

    summary_.file_version = u16_at(prefix, 4u);
    summary_.licensee_version = u16_at(prefix, 6u);
    if (summary_.file_version < 500u || summary_.file_version > 1000u) {
        throw PackageError("Unsupported or implausible UE3 package version.");
    }

    Cursor cursor(prefix, 8u);
    summary_.header_size = cursor.u32("HeadersSize");
    summary_.package_group = cursor.fstring("PackageGroup");
    summary_.package_flags = cursor.u32("PackageFlags");
    summary_.name_count = cursor.u32("NameCount");
    summary_.name_offset = cursor.u32("NameOffset");
    summary_.export_count = cursor.u32("ExportCount");
    summary_.export_offset = cursor.u32("ExportOffset");
    summary_.import_count = cursor.u32("ImportCount");
    summary_.import_offset = cursor.u32("ImportOffset");
    if (summary_.file_version >= 415u) {
        summary_.depends_offset = cursor.u32("DependsOffset");
    }

    if (summary_.file_version >= 623u) {
        (void)cursor.u32("ImportExportGuidsOffset");
        (void)cursor.u32("ImportGuidsCount");
        (void)cursor.u32("ExportGuidsCount");
    }
    if (summary_.file_version >= 584u) {
        (void)cursor.u32("ThumbnailTableOffset");
    }
    if (summary_.file_version >= 68u) {
        (void)cursor.take(16u, "PackageGuid");
        const auto generation_count = cursor.u32("GenerationCount");
        if (generation_count > 4096u) {
            throw PackageError("UE3 package generation count exceeds the safety limit.");
        }
        for (std::uint32_t i = 0u; i < generation_count; ++i) {
            (void)cursor.u32("Generation.ExportCount");
            (void)cursor.u32("Generation.NameCount");
            if (summary_.file_version >= 322u) {
                (void)cursor.u32("Generation.NetObjectCount");
            }
        }
    }
    if (summary_.file_version >= 245u) {
        summary_.engine_version = cursor.u32("EngineVersion");
    }
    if (summary_.file_version >= 277u) {
        summary_.cooker_version = cursor.u32("CookerVersion");
    }

    const std::size_t compression_flags_offset = cursor.offset();
    if (summary_.file_version < 334u) {
        throw PackageError("UE3 packages without compressed-chunk summary support are not enabled.");
    }
    summary_.compression_flags = cursor.u32("CompressionFlags");
    const auto chunk_count = cursor.u32("CompressedChunksCount");
    if (summary_.compression_flags != static_cast<std::uint32_t>(CompressionMethod::Zlib) &&
        summary_.compression_flags != static_cast<std::uint32_t>(CompressionMethod::Lzo1x) &&
        summary_.compression_flags != static_cast<std::uint32_t>(CompressionMethod::Lzx)) {
        throw PackageError("UE3 package uses an unknown compression method.");
    }
    if (chunk_count == 0u || chunk_count > kMaxChunks) {
        throw PackageError("UE3 compressed chunk count is outside the safety limit.");
    }

    std::uint64_t previous_virtual_end = 0u;
    std::uint64_t previous_physical_end = 0u;
    summary_.chunks.reserve(chunk_count);

    for (std::uint32_t index = 0u; index < chunk_count; ++index) {
        CompressedChunk chunk;
        chunk.uncompressed_offset = cursor.u32("CompressedChunk.UncompressedOffset");
        chunk.uncompressed_size = cursor.u32("CompressedChunk.UncompressedSize");
        chunk.physical_offset = cursor.u32("CompressedChunk.CompressedOffset");
        chunk.physical_size = cursor.u32("CompressedChunk.CompressedSize");

        if (chunk.uncompressed_size == 0u ||
            chunk.physical_size < 24u ||
            static_cast<std::uint64_t>(chunk.physical_offset) + chunk.physical_size >
                physical_size_) {
            throw PackageError("UE3 compressed chunk has an invalid or out-of-file range.");
        }
        if (index > 0u &&
            (chunk.uncompressed_offset < previous_virtual_end ||
             chunk.physical_offset < previous_physical_end)) {
            throw PackageError("UE3 compressed chunk ranges overlap or are out of order.");
        }
        previous_virtual_end = static_cast<std::uint64_t>(chunk.uncompressed_offset) +
                               chunk.uncompressed_size;
        previous_physical_end = static_cast<std::uint64_t>(chunk.physical_offset) +
                                chunk.physical_size;

        const auto chunk_header = read_file_range(
            path_, chunk.physical_offset, 16u, "UE3 compressed chunk header");
        if (u32_at(chunk_header, 0u) != kPackageTag) {
            throw PackageError("UE3 compressed chunk has an invalid package tag.");
        }
        chunk.block_size = u32_at(chunk_header, 4u);
        const auto total_compressed = u32_at(chunk_header, 8u);
        const auto total_uncompressed = u32_at(chunk_header, 12u);
        if (chunk.block_size == 0u || chunk.block_size > kMaxBlockSize ||
            total_uncompressed != chunk.uncompressed_size) {
            throw PackageError("UE3 compressed chunk block size or total length is inconsistent.");
        }

        const std::uint64_t block_count =
            (static_cast<std::uint64_t>(chunk.uncompressed_size) +
             chunk.block_size - 1u) / chunk.block_size;
        if (block_count == 0u || block_count > 65'536u) {
            throw PackageError("UE3 compressed chunk block count exceeds the safety limit.");
        }
        const std::uint64_t block_table_size = block_count * 8u;
        if (16u + block_table_size > chunk.physical_size) {
            throw PackageError("UE3 compressed chunk block table exceeds the chunk.");
        }
        const auto block_table = read_file_range(
            path_, static_cast<std::uint64_t>(chunk.physical_offset) + 16u,
            static_cast<std::size_t>(block_table_size), "UE3 compressed block table");

        std::uint64_t compressed_sum = 0u;
        std::uint64_t uncompressed_sum = 0u;
        chunk.blocks.reserve(static_cast<std::size_t>(block_count));
        for (std::uint64_t block_index = 0u; block_index < block_count; ++block_index) {
            const std::size_t table_offset = static_cast<std::size_t>(block_index * 8u);
            const auto compressed_size = u32_at(block_table, table_offset);
            const auto uncompressed_size = u32_at(block_table, table_offset + 4u);
            const auto expected_uncompressed = static_cast<std::uint32_t>(
                std::min<std::uint64_t>(chunk.block_size,
                    static_cast<std::uint64_t>(chunk.uncompressed_size) - uncompressed_sum));
            if (compressed_size == 0u || uncompressed_size != expected_uncompressed) {
                throw PackageError("UE3 compressed block has an invalid size entry.");
            }
            chunk.blocks.push_back(CompressedBlock{
                compressed_size,
                uncompressed_size,
                static_cast<std::uint64_t>(chunk.physical_offset) + 16u +
                    block_table_size + compressed_sum
            });
            compressed_sum += compressed_size;
            uncompressed_sum += uncompressed_size;
        }

        const std::uint64_t expected_physical =
            16u + block_table_size + compressed_sum;
        if (compressed_sum != total_compressed ||
            uncompressed_sum != total_uncompressed ||
            expected_physical != chunk.physical_size) {
            throw PackageError("UE3 compressed chunk aggregate lengths do not match its header.");
        }
        summary_.chunks.push_back(std::move(chunk));
    }
    if (summary_.file_version >= 482u) {
        summary_.u3_unk60 = cursor.u32("U3unk60");
    }

    // The chunk table is part of FPackageFileSummary. A disagreement means the
    // summary cursor/table parser is not aligned with this package version.
    if (compression_flags_offset + 8u +
            static_cast<std::size_t>(chunk_count) * 16u > prefix.size()) {
        throw PackageError("UE3 compressed chunk summary is truncated.");
    }

    if (summary_.name_count > kMaxTableEntries ||
        summary_.import_count > kMaxTableEntries ||
        summary_.export_count > kMaxTableEntries) {
        throw PackageError("UE3 package table count exceeds the safety limit.");
    }
    const auto logical_size = virtual_size(summary_);
    if (summary_.header_size > logical_size) {
        throw PackageError("UE3 HeadersSize exceeds the logical package bounds.");
    }
    if (summary_.depends_offset > logical_size) {
        throw PackageError("UE3 DependsOffset exceeds the logical package bounds.");
    }
    if (is_supported_outlast_dialect(summary_.file_version, summary_.licensee_version) &&
        summary_.import_count != 0u &&
        summary_.import_offset + static_cast<std::uint64_t>(summary_.import_count) *
            kImportEntrySize != summary_.export_offset &&
        summary_.export_offset > summary_.import_offset) {
        throw PackageError("Outlast import table does not end at ExportOffset.");
    }
    for (const auto& item : {
             std::pair<std::uint32_t, std::uint32_t>{summary_.name_count, summary_.name_offset},
             {summary_.import_count, summary_.import_offset},
             {summary_.export_count, summary_.export_offset}}) {
        if (item.first != 0u && (item.second == 0u || item.second >= logical_size)) {
            throw PackageError("UE3 package table offset is outside the logical package.");
        }
    }
}

std::vector<std::uint8_t> PackageReader::read_block(
    const CompressedChunk& chunk, const CompressedBlock& block) const {
    {
        std::lock_guard<std::mutex> lock(file_->cache_mutex);
        const auto cached = file_->block_cache.find(block.physical_offset);
        if (cached != file_->block_cache.end()) {
            return cached->second;
        }
    }
    auto compressed = read_file_range(path_, block.physical_offset,
                                      block.compressed_size, "UE3 compressed data block");
    std::vector<std::uint8_t> output(block.uncompressed_size);

    if (summary_.compression_flags == static_cast<std::uint32_t>(CompressionMethod::Zlib)) {
        uLongf output_size = static_cast<uLongf>(output.size());
        const int result = uncompress(
            reinterpret_cast<Bytef*>(output.data()), &output_size,
            reinterpret_cast<const Bytef*>(compressed.data()),
            static_cast<uLong>(compressed.size()));
        if (result != Z_OK || output_size != output.size()) {
            throw PackageError("UE3 zlib block decompression failed or returned an unexpected length.");
        }
    } else if (summary_.compression_flags == static_cast<std::uint32_t>(CompressionMethod::Lzo1x)) {
        std::size_t output_size = output.size();
        const auto result = lzokay::decompress(
            compressed.data(), compressed.size(),
            output.data(), output.size(), output_size);
        if (result != lzokay::EResult::Success || output_size != output.size()) {
            throw PackageError("UE3 LZO1X block decompression failed or returned an unexpected length.");
        }
    } else {
        throw PackageError("UE3 package uses LZX compression; LZX decoding is not implemented.");
    }
    {
        std::lock_guard<std::mutex> lock(file_->cache_mutex);
        constexpr std::size_t kMaxCachedBlocks = 4u;
        while (file_->block_cache.size() >= kMaxCachedBlocks &&
               !file_->block_cache_order.empty()) {
            const auto oldest = file_->block_cache_order.front();
            file_->block_cache_order.pop_front();
            file_->block_cache.erase(oldest);
        }
        file_->block_cache[block.physical_offset] = output;
        file_->block_cache_order.push_back(block.physical_offset);
    }
    (void)chunk;
    return output;
}

std::vector<std::uint8_t> PackageReader::read_at(
    std::uint64_t offset, std::size_t size) const {
    const std::uint64_t logical_end = static_cast<std::uint64_t>(virtual_size(summary_));
    if (size > kMaxReadBytes || offset > logical_end ||
        static_cast<std::uint64_t>(size) > logical_end - offset) {
        throw PackageError("Requested UE3 logical read is outside the configured bounds.");
    }
    std::vector<std::uint8_t> result;
    result.reserve(size);
    if (size == 0u) {
        return result;
    }

    std::uint64_t cursor = offset;
    std::size_t remaining = size;
    const auto first_chunk = std::min_element(
        summary_.chunks.begin(), summary_.chunks.end(),
        [](const CompressedChunk& a, const CompressedChunk& b) {
            return a.uncompressed_offset < b.uncompressed_offset;
        });
    const std::uint64_t first_compressed_offset = first_chunk->uncompressed_offset;

    while (remaining > 0u) {
        if (cursor < first_compressed_offset) {
            const std::size_t amount = static_cast<std::size_t>(
                std::min<std::uint64_t>(remaining, first_compressed_offset - cursor));
            const auto direct = read_file_range(path_, cursor, amount, "uncompressed UE3 summary");
            result.insert(result.end(), direct.begin(), direct.end());
            cursor += amount;
            remaining -= amount;
            continue;
        }

        const auto selected = std::find_if(
            summary_.chunks.begin(), summary_.chunks.end(),
            [cursor](const CompressedChunk& item) {
                return cursor >= item.uncompressed_offset &&
                       cursor < static_cast<std::uint64_t>(item.uncompressed_offset) +
                                    item.uncompressed_size;
            });
        if (selected == summary_.chunks.end()) {
            throw PackageError("UE3 logical read reached an unmapped virtual package range.");
        }
        const auto relative = cursor - selected->uncompressed_offset;
        const auto block_index = static_cast<std::size_t>(relative / selected->block_size);
        if (block_index >= selected->blocks.size()) {
            throw PackageError("UE3 block index is outside the compressed chunk.");
        }
        const auto decoded = read_block(*selected, selected->blocks[block_index]);
        const auto within_block = static_cast<std::size_t>(relative % selected->block_size);
        if (within_block >= decoded.size()) {
            throw PackageError("UE3 block offset exceeds decoded block size.");
        }
        const auto amount = std::min(remaining, decoded.size() - within_block);
        if (amount == 0u) {
            throw PackageError("UE3 logical read made no progress.");
        }
        result.insert(result.end(), decoded.begin() + static_cast<std::ptrdiff_t>(within_block),
                      decoded.begin() + static_cast<std::ptrdiff_t>(within_block + amount));
        cursor += amount;
        remaining -= amount;
    }
    return result;
}

BlockVerification PackageReader::verify_all_blocks() const {
    BlockVerification result;
    for (const auto& chunk : summary_.chunks) {
        for (const auto& block : chunk.blocks) {
            const auto decoded = read_block(chunk, block);
            if (decoded.size() != block.uncompressed_size) {
                throw PackageError("UE3 compressed block verification returned an unexpected length.");
            }
            if (result.verified_block_count == std::numeric_limits<std::uint32_t>::max() ||
                result.verified_uncompressed_bytes >
                    std::numeric_limits<std::uint64_t>::max() - decoded.size()) {
                throw PackageError("UE3 compressed block verification counters overflow.");
            }
            ++result.verified_block_count;
            result.verified_uncompressed_bytes += decoded.size();
        }
    }
    return result;
}

std::vector<NameEntry> PackageReader::read_name_table() const {
    if (summary_.name_count == 0u) {
        return {};
    }
    std::uint64_t table_end = virtual_size(summary_);
    for (const auto offset : {summary_.import_offset, summary_.export_offset, summary_.depends_offset}) {
        if (offset > summary_.name_offset && offset < table_end) {
            table_end = offset;
        }
    }

    std::uint64_t cursor = summary_.name_offset;
    const std::size_t flag_size = summary_.file_version >= 195u ? 8u : 4u;
    std::vector<NameEntry> names;
    names.reserve(summary_.name_count);

    for (std::uint32_t index = 0u; index < summary_.name_count; ++index) {
        const auto length_bytes = read_at(cursor, 4u);
        const auto length = i32_at(length_bytes, 0u);
        cursor += 4u;
        if (length == std::numeric_limits<std::int32_t>::min() ||
            static_cast<std::uint32_t>(length < 0 ? -length : length) > kMaxStringChars) {
            throw PackageError("UE3 FName entry has an unreasonable string length.");
        }

        std::string value;
        if (length > 0) {
            const auto raw = read_at(cursor, static_cast<std::size_t>(length));
            cursor += static_cast<std::uint32_t>(length);
            if (raw.empty() || raw.back() != 0u) {
                throw PackageError("UE3 FName ANSI string is not NUL terminated.");
            }
            value.assign(raw.begin(), raw.end() - 1);
        } else if (length < 0) {
            const auto units = static_cast<std::size_t>(-length);
            const auto raw = read_at(cursor, units * 2u);
            cursor += static_cast<std::uint64_t>(units * 2u);
            if (raw.size() < 2u || raw[raw.size() - 1u] != 0u || raw[raw.size() - 2u] != 0u) {
                throw PackageError("UE3 FName UTF-16 string is not NUL terminated.");
            }
            Cursor string_cursor(raw, 0u);
            (void)string_cursor;
            // Decode the UTF-16LE payload using the same strict surrogate rules.
            // FString encoding is length-prefixed; prepend its negative unit count.
            std::vector<std::uint8_t> encoded;
            const auto signed_length = -length;
            const auto length_u32 = static_cast<std::uint32_t>(signed_length);
            encoded.resize(4u + raw.size());
            encoded[0] = static_cast<std::uint8_t>(length_u32);
            encoded[1] = static_cast<std::uint8_t>(length_u32 >> 8u);
            encoded[2] = static_cast<std::uint8_t>(length_u32 >> 16u);
            encoded[3] = static_cast<std::uint8_t>(length_u32 >> 24u);
            std::copy(raw.begin(), raw.end(), encoded.begin() + 4);
            Cursor name_cursor(encoded, 0u);
            value = name_cursor.fstring("FName");
        }

        const auto flag_bytes = read_at(cursor, flag_size);
        const std::uint64_t flags = flag_size == 8u
            ? u64_at(flag_bytes, 0u)
            : u32_at(flag_bytes, 0u);
        cursor += flag_size;
        if (cursor > table_end) {
            throw PackageError("UE3 name table overlaps the following package table.");
        }
        names.push_back(NameEntry{index, std::move(value), flags});
    }
    return names;
}

std::vector<ImportEntry> PackageReader::read_import_table(
    const std::vector<NameEntry>& names) const {
    if (summary_.import_count == 0u) {
        return {};
    }
    if (names.size() != summary_.name_count) {
        throw PackageError("UE3 import table requires the complete name table.");
    }
    const std::uint64_t table_size =
        static_cast<std::uint64_t>(summary_.import_count) * kImportEntrySize;
    if (static_cast<std::uint64_t>(summary_.import_offset) + table_size >
        virtual_size(summary_)) {
        throw PackageError("UE3 import table exceeds the logical package bounds.");
    }
    if (summary_.export_offset > summary_.import_offset &&
        static_cast<std::uint64_t>(summary_.import_offset) + table_size >
            summary_.export_offset) {
        throw PackageError("UE3 import table overlaps the export table.");
    }

    std::vector<ImportEntry> imports;
    imports.reserve(summary_.import_count);
    for (std::uint32_t index = 0u; index < summary_.import_count; ++index) {
        const std::uint64_t entry_offset =
            static_cast<std::uint64_t>(summary_.import_offset) +
            static_cast<std::uint64_t>(index) * kImportEntrySize;
        const auto class_package = read_fname(*this, entry_offset, summary_.name_count, "Import.ClassPackage");
        const auto class_name = read_fname(*this, entry_offset + 8u, summary_.name_count, "Import.ClassName");
        const auto package_bytes = read_at(entry_offset + 16u, 4u);
        const auto package_index = i32_at(package_bytes, 0u);
        const auto object_name = read_fname(*this, entry_offset + 20u, summary_.name_count, "Import.ObjectName");
        validate_object_reference(package_index, summary_.import_count,
                                  summary_.export_count, "Import.PackageIndex");
        imports.push_back(ImportEntry{
            index,
            names[class_package.first].value,
            class_package.second,
            names[class_name.first].value,
            class_name.second,
            package_index,
            names[object_name.first].value,
            object_name.second
        });
    }
    return imports;
}


std::vector<ExportEntry> PackageReader::read_export_table(
    const std::vector<NameEntry>& names) const {
    if (summary_.export_count == 0u) {
        return {};
    }
    if (names.size() != summary_.name_count) {
        throw PackageError("UE3 export table requires the complete name table.");
    }
    if (!is_supported_outlast_dialect(summary_.file_version, summary_.licensee_version)) {
        throw PackageError("UE3 export parser is only enabled for the measured Outlast 868/3 and 860/2 dialects.");
    }
    if (summary_.depends_offset <= summary_.export_offset ||
        summary_.depends_offset > virtual_size(summary_)) {
        throw PackageError("UE3 export table has no valid DependsOffset boundary.");
    }

    std::uint64_t cursor = summary_.export_offset;
    const std::uint64_t table_end = summary_.depends_offset;
    std::vector<ExportEntry> exports;
    exports.reserve(summary_.export_count);

    for (std::uint32_t index = 0u; index < summary_.export_count; ++index) {
        const auto record_start = cursor;

        const auto class_bytes = read_at(cursor, 4u);
        const auto class_index = i32_at(class_bytes, 0u);
        cursor += 4u;

        const auto super_bytes = read_at(cursor, 4u);
        const auto super_index = i32_at(super_bytes, 0u);
        cursor += 4u;

        const auto package_bytes = read_at(cursor, 4u);
        const auto package_index = i32_at(package_bytes, 0u);
        cursor += 4u;

        const auto object_name = read_fname(*this, cursor, summary_.name_count,
                                            "Export.ObjectName");
        cursor += 8u;

        std::int32_t archetype = 0;
        if (summary_.file_version >= 220u) {
            const auto bytes = read_at(cursor, 4u);
            archetype = i32_at(bytes, 0u);
            cursor += 4u;
        }

        const auto object_flags_bytes = read_at(cursor, 4u);
        const auto object_flags = u32_at(object_flags_bytes, 0u);
        cursor += 4u;

        std::uint32_t object_flags2 = 0u;
        if (summary_.file_version >= 195u) {
            const auto bytes = read_at(cursor, 4u);
            object_flags2 = u32_at(bytes, 0u);
            cursor += 4u;
        }

        const auto serial_size_bytes = read_at(cursor, 4u);
        const auto serial_size = i32_at(serial_size_bytes, 0u);
        cursor += 4u;
        if (serial_size < 0) {
            throw PackageError("UE3 export record has a negative SerialSize.");
        }

        std::int32_t serial_offset = 0;
        if (serial_size != 0 || summary_.file_version >= 249u) {
            const auto bytes = read_at(cursor, 4u);
            serial_offset = i32_at(bytes, 0u);
            cursor += 4u;
        }
        if (serial_size > 0) {
            if (serial_offset < 0 ||
                static_cast<std::uint64_t>(serial_offset) +
                    static_cast<std::uint32_t>(serial_size) > virtual_size(summary_)) {
                throw PackageError("UE3 export serial data range is outside the logical package.");
            }
        }

        std::uint32_t export_flags = 0u;
        if (summary_.file_version >= 247u) {
            const auto bytes = read_at(cursor, 4u);
            export_flags = u32_at(bytes, 0u);
            cursor += 4u;
        }

        std::vector<std::int32_t> net_object_counts;
        std::array<std::uint8_t, 16> package_guid{};
        if (summary_.file_version >= 322u) {
            const auto count_bytes = read_at(cursor, 4u);
            const auto count = i32_at(count_bytes, 0u);
            cursor += 4u;
            if (count < 0 || static_cast<std::uint32_t>(count) > kMaxNetObjectCounts) {
                throw PackageError("UE3 export NetObjectCount array exceeds its safety limit.");
            }
            const auto array_bytes = static_cast<std::size_t>(count) * 4u;
            if (cursor > table_end || array_bytes > table_end - cursor ||
                16u > table_end - cursor - array_bytes) {
                throw PackageError("UE3 export NetObjectCount/GUID exceeds DependsOffset.");
            }
            net_object_counts.reserve(static_cast<std::size_t>(count));
            if (count > 0) {
                const auto bytes = read_at(cursor, array_bytes);
                for (std::int32_t item = 0; item < count; ++item) {
                    net_object_counts.push_back(
                        i32_at(bytes, static_cast<std::size_t>(item) * 4u));
                }
                cursor += array_bytes;
            }
            const auto guid_bytes = read_at(cursor, package_guid.size());
            std::copy(guid_bytes.begin(), guid_bytes.end(), package_guid.begin());
            cursor += package_guid.size();
        }

        std::int32_t u3_unk6c = 0;
        if (summary_.file_version >= 475u) {
            const auto bytes = read_at(cursor, 4u);
            u3_unk6c = i32_at(bytes, 0u);
            cursor += 4u;
        }

        if (cursor > table_end) {
            throw PackageError("UE3 export record overruns the DependsOffset boundary.");
        }
        validate_object_reference(class_index, summary_.import_count,
                                  summary_.export_count, "Export.ClassIndex");
        validate_object_reference(super_index, summary_.import_count,
                                  summary_.export_count, "Export.SuperIndex");
        validate_object_reference(package_index, summary_.import_count,
                                  summary_.export_count, "Export.PackageIndex");
        validate_object_reference(archetype, summary_.import_count,
                                  summary_.export_count, "Export.Archetype");

        exports.push_back(ExportEntry{
            index,
            class_index,
            super_index,
            package_index,
            names[object_name.first].value,
            object_name.second,
            archetype,
            object_flags,
            object_flags2,
            serial_size,
            serial_offset,
            export_flags,
            std::move(net_object_counts),
            package_guid,
            u3_unk6c
        });

        if (cursor <= record_start) {
            throw PackageError("UE3 export parser made no progress.");
        }
    }

    if (cursor != table_end) {
        std::ostringstream message;
        message << "UE3 export table ended at 0x" << std::hex << cursor
                << " but DependsOffset is 0x" << table_end << ".";
        throw PackageError(message.str());
    }
    return exports;
}


TaggedPropertyBlock PackageReader::read_tagged_properties(
    const ExportEntry& export_entry,
    const std::vector<NameEntry>& names) const {
    return read_tagged_properties_after_prefix(export_entry, names, 0u);
}

TaggedPropertyBlock PackageReader::read_tagged_properties_after_prefix(
    const ExportEntry& export_entry,
    const std::vector<NameEntry>& names,
    std::uint32_t prefix_bytes) const {
    if (!is_supported_outlast_dialect(summary_.file_version, summary_.licensee_version)) {
        throw PackageError("Tagged-property parsing is only enabled for measured Outlast 868/3 and 860/2 packages.");
    }
    if (names.size() != summary_.name_count) {
        throw PackageError("Tagged-property parsing requires the complete UE3 name table.");
    }
    if (export_entry.index >= summary_.export_count) {
        throw PackageError("Tagged-property export index is outside the package export table.");
    }
    if (export_entry.serial_size < 0 || export_entry.serial_size == 0) {
        throw PackageError("Tagged-property export has no positive serial-data range.");
    }
    if (static_cast<std::uint64_t>(export_entry.serial_size) > kMaxReadBytes ||
        export_entry.serial_offset < 0) {
        throw PackageError("Tagged-property export serial range is outside configured safety limits.");
    }
    const auto serial_begin = static_cast<std::uint64_t>(export_entry.serial_offset);
    const auto full_serial_size = static_cast<std::size_t>(export_entry.serial_size);
    if (prefix_bytes > full_serial_size ||
        (prefix_bytes != 0u && (prefix_bytes % 4u) != 0u)) {
        throw PackageError("Tagged-property diagnostic prefix is outside the export serial range.");
    }
    const auto logical_size = virtual_size(summary_);
    if (serial_begin > logical_size ||
        static_cast<std::uint64_t>(full_serial_size) > logical_size - serial_begin) {
        throw PackageError("Tagged-property export serial range exceeds the logical package.");
    }

    const auto stream_begin = serial_begin + prefix_bytes;
    const auto stream_size = full_serial_size - prefix_bytes;
    if (stream_size < 8u) {
        throw PackageError("Tagged-property stream is too short after its diagnostic prefix.");
    }
    const auto serial = read_at(stream_begin, stream_size);
    PropertyCursor cursor(serial);
    TaggedPropertyBlock result;
    result.serial_offset = serial_begin;
    result.serial_size = static_cast<std::uint32_t>(full_serial_size);
    result.serial_prefix_bytes = prefix_bytes;
    constexpr std::size_t kMaxTaggedProperties = 65'536u;
    result.properties.reserve(std::min<std::size_t>(serial.size() / 16u,
                                                    kMaxTaggedProperties));

    while (cursor.remaining() >= 8u) {
        if (result.properties.size() >= kMaxTaggedProperties) {
            throw PackageError("UE3 tagged-property count exceeds the configured safety limit.");
        }

        const auto tag_begin = cursor.offset();
        const auto property_name = read_property_fname(cursor, names, "Property.Name");
        const auto& property_name_text = names[property_name.index].value;
        if (property_name_text == "None" && property_name.number == 0) {
            result.bytes_consumed = prefix_bytes + static_cast<std::uint32_t>(cursor.offset());
            result.terminator_offset = stream_begin + tag_begin;
            result.native_tail_offset = stream_begin + cursor.offset();
            result.trailing_native_bytes = cursor.take(cursor.remaining(), "native object tail");
            return result;
        }

        const auto property_type = read_property_fname(cursor, names, "Property.Type");
        const auto& property_type_text = names[property_type.index].value;
        const auto data_size = cursor.i32("Property.DataSize");
        const auto array_index = cursor.i32("Property.ArrayIndex");
        if (data_size < 0 || static_cast<std::uint64_t>(data_size) > kMaxReadBytes) {
            throw PackageError("UE3 tagged-property DataSize is negative or exceeds the safety limit.");
        }
        if (array_index < 0) {
            throw PackageError("UE3 tagged-property ArrayIndex is negative.");
        }

        TaggedProperty property;
        property.tag_offset = stream_begin + tag_begin;
        property.name = property_name_text;
        property.name_number = property_name.number;
        property.type = property_type_text;
        property.type_number = property_type.number;
        property.data_size = data_size;
        property.array_index = array_index;

        if (property_type_text == "StructProperty") {
            const auto struct_name = read_property_fname(cursor, names, "Property.StructName");
            property.struct_name = names[struct_name.index].value;
            property.struct_name_number = struct_name.number;
        } else if (property_type_text == "BoolProperty") {
            property.has_bool_value = true;
            if (summary_.file_version < 673u) {
                const auto value = cursor.i32("Property.BoolValue");
                property.bool_value = static_cast<std::uint32_t>(value);
            } else {
                property.bool_value = cursor.u8("Property.BoolValue");
            }
        } else if (property_type_text == "ByteProperty" &&
                   summary_.file_version >= 633u) {
            const auto enum_name = read_property_fname(cursor, names, "Property.EnumName");
            property.enum_name = names[enum_name.index].value;
            property.enum_name_number = enum_name.number;
        }

        const auto header_size = cursor.offset() - tag_begin;
        if (header_size > std::numeric_limits<std::uint32_t>::max()) {
            throw PackageError("UE3 tagged-property header exceeds the supported offset range.");
        }
        property.tag_header_size = static_cast<std::uint32_t>(header_size);
        property.value_offset = stream_begin + cursor.offset();

        property.value_bytes = cursor.take(
            static_cast<std::size_t>(data_size), "Property.Value");
        // Decode only stable UE3 encodings whose complete field layout and
        // exact byte width are known. Unknown/compound values remain opaque.
        const auto& value = property.value_bytes;
        if (property_type_text == "StructProperty" &&
            property.struct_name == "Vector" && value.size() == 12u) {
            // UE3 FVector is three IEEE-754 binary32 components (X, Y, Z).
            property.decoded_value = PropertyVector3{
                f32_at(value, 0u), f32_at(value, 4u), f32_at(value, 8u)};
        } else if (property_type_text == "StructProperty" &&
                   property.struct_name == "Rotator" && value.size() == 12u) {
            // UE3 FRotator is three signed 32-bit angle units (Pitch, Yaw, Roll).
            property.decoded_value = PropertyRotator{
                i32_at(value, 0u), i32_at(value, 4u), i32_at(value, 8u)};
        } else if (property_type_text == "BoolProperty") {
            property.decoded_value = property.bool_value != 0u;
        } else if (property_type_text == "IntProperty") {
            if (value.size() != 4u) throw PackageError("UE3 IntProperty does not have a four-byte value.");
            property.decoded_value = i32_at(value, 0u);
        } else if (property_type_text == "FloatProperty") {
            if (value.size() != 4u) throw PackageError("UE3 FloatProperty does not have a four-byte value.");
            property.decoded_value = f32_at(value, 0u);
        } else if (property_type_text == "Int64Property") {
            if (value.size() != 8u) throw PackageError("UE3 Int64Property does not have an eight-byte value.");
            const auto bits = u64_at(value, 0u);
            std::int64_t decoded{};
            static_assert(sizeof(decoded) == sizeof(bits), "UE3 Int64Property requires a 64-bit integer type.");
            std::memcpy(&decoded, &bits, sizeof(decoded));
            property.decoded_value = decoded;
        } else if (property_type_text == "QWordProperty") {
            if (value.size() != 8u) throw PackageError("UE3 QWordProperty does not have an eight-byte value.");
            property.decoded_value = u64_at(value, 0u);
        } else if (property_type_text == "DoubleProperty") {
            if (value.size() != 8u) throw PackageError("UE3 DoubleProperty does not have an eight-byte value.");
            const auto bits = u64_at(value, 0u);
            double decoded{};
            static_assert(sizeof(decoded) == sizeof(bits), "UE3 DoubleProperty requires binary64 storage.");
            static_assert(std::numeric_limits<double>::is_iec559, "UE3 DoubleProperty requires IEEE-754 binary64.");
            std::memcpy(&decoded, &bits, sizeof(decoded));
            property.decoded_value = decoded;
        } else if (property_type_text == "ByteProperty") {
            if (value.size() != 1u) throw PackageError("UE3 ByteProperty does not have a one-byte value.");
            if (!property.enum_name.empty() && property.enum_name != "None") {
                property.decoded_value = PropertyByteEnumValue{
                    property.enum_name, property.enum_name_number, value.front()};
            } else {
                property.decoded_value = value.front();
            }
        } else if (property_type_text == "NameProperty") {
            if (value.size() != 8u) throw PackageError("UE3 NameProperty does not have an eight-byte FName value.");
            const auto index = i32_at(value, 0u);
            const auto number = i32_at(value, 4u);
            if (index < 0 || static_cast<std::size_t>(index) >= names.size() || number < 0) {
                throw PackageError("UE3 NameProperty contains an invalid FName reference.");
            }
            property.decoded_value = PropertyNameValue{static_cast<std::uint32_t>(index), number, names[static_cast<std::size_t>(index)].value};
        } else if (property_type_text == "ObjectProperty") {
            if (value.size() != 4u) throw PackageError("UE3 ObjectProperty does not have a four-byte package index.");
            const auto package_index = i32_at(value, 0u);
            validate_object_reference(package_index, summary_.import_count,
                                      summary_.export_count, "ObjectProperty.Value");
            property.decoded_value = PropertyObjectReference{package_index};
        } else if (property_type_text == "ClassProperty") {
            // UClassProperty serializes its class target as the same signed
            // FPackageIndex representation used by UObject references.
            if (value.size() != 4u) throw PackageError("UE3 ClassProperty does not have a four-byte package index.");
            const auto package_index = i32_at(value, 0u);
            validate_object_reference(package_index, summary_.import_count,
                                      summary_.export_count, "ClassProperty.Value");
            property.decoded_value = PropertyClassReference{package_index};
        } else if (property_type_text == "StrProperty") {
            Cursor string_cursor(value, 0u);
            const auto decoded = string_cursor.fstring("StrProperty.Value");
            if (string_cursor.offset() != value.size()) {
                throw PackageError("UE3 StrProperty has trailing bytes after its FString value.");
            }
            property.decoded_value = decoded;
        }
        result.properties.push_back(std::move(property));
    }

    throw PackageError("UE3 tagged-property block ended before its None terminator.");
}

std::vector<TaggedPropertyPrefixCandidate> PackageReader::probe_tagged_property_prefixes(
    const ExportEntry& export_entry,
    const std::vector<NameEntry>& names,
    std::uint32_t maximum_prefix_bytes) const {
    constexpr std::uint32_t kMaximumDiagnosticPrefixBytes = 256u;
    if (maximum_prefix_bytes == 0u ||
        maximum_prefix_bytes > kMaximumDiagnosticPrefixBytes ||
        (maximum_prefix_bytes % 4u) != 0u) {
        throw PackageError("Tagged-property prefix probe requires a 4-byte-aligned limit from 4 to 256 bytes.");
    }
    if (names.size() != summary_.name_count) {
        throw PackageError("Tagged-property prefix probe requires the complete UE3 name table.");
    }
    if (export_entry.serial_size <= 0 || export_entry.serial_offset < 0 ||
        static_cast<std::uint64_t>(export_entry.serial_size) > kMaxReadBytes) {
        throw PackageError("Tagged-property prefix probe received an invalid export serial range.");
    }

    const auto serial_begin = static_cast<std::uint64_t>(export_entry.serial_offset);
    const auto serial_size = static_cast<std::uint32_t>(export_entry.serial_size);
    std::vector<TaggedPropertyPrefixCandidate> candidates;

    for (std::uint32_t prefix = 4u;
         prefix <= maximum_prefix_bytes && prefix <= serial_size &&
             serial_size - prefix >= 24u;
         prefix += 4u) {
        try {
            // Cheap structural gate before invoking the full strict parser:
            // a real UE3 tag starts with two valid FNames and bounded size/index.
            const auto header = read_at(serial_begin + prefix, 24u);
            const auto property_name_index = i32_at(header, 0u);
            const auto property_name_number = i32_at(header, 4u);
            const auto property_type_index = i32_at(header, 8u);
            const auto property_type_number = i32_at(header, 12u);
            const auto data_size = i32_at(header, 16u);
            const auto array_index = i32_at(header, 20u);
            if (property_name_index <= 0 ||
                static_cast<std::size_t>(property_name_index) >= names.size() ||
                property_name_number < 0 ||
                property_type_index < 0 ||
                static_cast<std::size_t>(property_type_index) >= names.size() ||
                property_type_number < 0 || data_size < 0 ||
                static_cast<std::uint64_t>(data_size) > kMaxReadBytes ||
                array_index < 0) {
                continue;
            }

            const auto& property_name = names[static_cast<std::size_t>(property_name_index)].value;
            const auto& property_type = names[static_cast<std::size_t>(property_type_index)].value;
            if (property_name == "None" || property_type.size() < 8u ||
                property_type.compare(property_type.size() - 8u, 8u, "Property") != 0) {
                continue;
            }

            const auto block = read_tagged_properties_after_prefix(
                export_entry, names, prefix);
            if (block.properties.empty()) {
                continue;
            }
            candidates.push_back(TaggedPropertyPrefixCandidate{
                prefix,
                static_cast<std::uint32_t>(block.properties.size()),
                static_cast<std::uint32_t>(block.trailing_native_bytes.size())
            });
        } catch (const std::bad_alloc&) {
            throw;
        } catch (const PackageError&) {
            // The offset is a diagnostic candidate only; malformed/incomplete
            // streams are ignored and never become accepted runtime payloads.
        }
    }
    return candidates;
}

DependencyTable PackageReader::read_dependency_table() const {
    DependencyTable result;
    if (summary_.export_count == 0u) {
        return result;
    }
    if (!is_supported_outlast_dialect(summary_.file_version, summary_.licensee_version)) {
        throw PackageError("Dependency table parsing is only enabled for the measured Outlast 868/3 and 860/2 dialects.");
    }
    if (summary_.depends_offset == 0u ||
        summary_.header_size < summary_.depends_offset ||
        summary_.header_size > virtual_size(summary_)) {
        throw PackageError("UE3 dependency table does not have a valid HeaderSize/DependsOffset range.");
    }

    constexpr std::uint32_t kMaxDependenciesPerExport = 65'536u;
    constexpr std::uint64_t kMaxTotalDependencies = 1'000'000u;
    const std::uint64_t table_begin = summary_.depends_offset;
    const std::uint64_t table_end = summary_.header_size;
    std::uint64_t cursor = table_begin;
    std::uint64_t total_dependencies = 0u;
    result.entries.reserve(summary_.export_count);

    for (std::uint32_t export_index = 0u;
         export_index < summary_.export_count; ++export_index) {
        if (cursor > table_end || 4u > table_end - cursor) {
            throw PackageError("UE3 dependency table is truncated before an export entry.");
        }
        const auto count_bytes = read_at(cursor, 4u);
        const auto count = i32_at(count_bytes, 0u);
        cursor += 4u;
        if (count < 0 ||
            static_cast<std::uint32_t>(count) > kMaxDependenciesPerExport) {
            throw PackageError("UE3 dependency array count is negative or exceeds the safety limit.");
        }
        const std::uint64_t array_size =
            static_cast<std::uint64_t>(static_cast<std::uint32_t>(count)) * 4u;
        if (cursor > table_end || array_size > table_end - cursor) {
            throw PackageError("UE3 dependency array extends beyond HeaderSize.");
        }
        total_dependencies += static_cast<std::uint32_t>(count);
        if (total_dependencies > kMaxTotalDependencies) {
            throw PackageError("UE3 package dependency count exceeds the global safety limit.");
        }

        DependencyEntry entry;
        entry.export_index = export_index;
        entry.package_indices.reserve(static_cast<std::size_t>(count));
        if (count > 0) {
            const auto bytes = read_at(cursor, static_cast<std::size_t>(array_size));
            for (std::int32_t item = 0; item < count; ++item) {
                const auto reference = i32_at(bytes, static_cast<std::size_t>(item) * 4u);
                validate_object_reference(reference, summary_.import_count,
                                          summary_.export_count,
                                          "DependsMap.PackageIndex");
                entry.package_indices.push_back(reference);
            }
            cursor += array_size;
        }
        result.entries.push_back(std::move(entry));
    }

    const std::uint64_t consumed = cursor - table_begin;
    const std::uint64_t trailing = table_end - cursor;
    if (consumed > std::numeric_limits<std::uint32_t>::max() ||
        trailing > std::numeric_limits<std::uint32_t>::max()) {
        throw PackageError("UE3 dependency table accounting exceeds the supported range.");
    }
    result.bytes_consumed = static_cast<std::uint32_t>(consumed);
    result.trailing_header_bytes = static_cast<std::uint32_t>(trailing);
    return result;
}

}  // namespace outlast::ue3
