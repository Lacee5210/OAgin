#include "outlast/ue3/enum_reflection.hpp"
#include "outlast/ue3/package_reader.hpp"
#include "outlast/ue3/object_graph.hpp"
#include "outlast/ue3/package_catalog.hpp"
#include "lzokay.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

#include <zlib.h>

namespace {

using Bytes = std::vector<std::uint8_t>;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

void write_u16(Bytes& bytes, std::size_t offset, std::uint16_t value) {
    require(offset <= bytes.size() && bytes.size() - offset >= 2u, "write_u16 out of bounds");
    bytes[offset] = static_cast<std::uint8_t>(value);
    bytes[offset + 1u] = static_cast<std::uint8_t>(value >> 8u);
}

void write_u32(Bytes& bytes, std::size_t offset, std::uint32_t value) {
    require(offset <= bytes.size() && bytes.size() - offset >= 4u, "write_u32 out of bounds");
    for (unsigned int i = 0; i < 4u; ++i) {
        bytes[offset + i] = static_cast<std::uint8_t>(value >> (8u * i));
    }
}

void append_u32(Bytes& bytes, std::uint32_t value) {
    const auto offset = bytes.size();
    bytes.resize(offset + 4u);
    write_u32(bytes, offset, value);
}

void append_i32(Bytes& bytes, std::int32_t value) {
    append_u32(bytes, static_cast<std::uint32_t>(value));
}

void append_u64(Bytes& bytes, std::uint64_t value) {
    append_u32(bytes, static_cast<std::uint32_t>(value));
    append_u32(bytes, static_cast<std::uint32_t>(value >> 32u));
}

void append_fstring(Bytes& bytes, const std::string& value) {
    append_i32(bytes, static_cast<std::int32_t>(value.size() + 1u));
    bytes.insert(bytes.end(), value.begin(), value.end());
    bytes.push_back(0u);
}

void append_fname(Bytes& bytes, std::int32_t index, std::int32_t number = 0) {
    append_i32(bytes, index);
    append_i32(bytes, number);
}

Bytes build_tagged_property_payload() {
    Bytes payload;

    // Health: IntProperty, 4-byte opaque value.
    append_fname(payload, 3);  // Health
    append_fname(payload, 4);  // IntProperty
    append_i32(payload, 4);    // DataSize
    append_i32(payload, 0);    // ArrayIndex
    append_i32(payload, 100);

    // bAlive: BoolProperty value is stored in the tag header for UE3 >= 673.
    append_fname(payload, 5);  // bAlive
    append_fname(payload, 6);  // BoolProperty
    append_i32(payload, 0);    // DataSize
    append_i32(payload, 0);    // ArrayIndex
    payload.push_back(1u);     // BoolValue

    // Tint: UE3 Vector/FVector is three binary32 values.
    append_fname(payload, 7);  // Tint
    append_fname(payload, 8);  // StructProperty
    append_i32(payload, 12);   // DataSize
    append_i32(payload, 0);    // ArrayIndex
    append_fname(payload, 9);  // Vector
    append_u32(payload, 0x3F800000u); // X = 1.0f
    append_u32(payload, 0xC0000000u); // Y = -2.0f
    append_u32(payload, 0x40600000u); // Z = 3.5f

    // Mode: ByteProperty with the optional enum FName.
    append_fname(payload, 10); // Mode
    append_fname(payload, 11); // ByteProperty
    append_i32(payload, 1);    // DataSize
    append_i32(payload, 0);    // ArrayIndex
    append_fname(payload, 12); // EMode
    payload.push_back(2u);
    // Speed: FloatProperty (IEEE-754 binary32, 1.5).
    append_fname(payload, 13); append_fname(payload, 14);
    append_i32(payload, 4); append_i32(payload, 0); append_u32(payload, 0x3FC00000u);
    // Target: ObjectProperty containing a signed import package index.
    append_fname(payload, 15); append_fname(payload, 16);
    append_i32(payload, 4); append_i32(payload, 0); append_i32(payload, -1);
    // StateName: FName value.
    append_fname(payload, 17); append_fname(payload, 18);
    append_i32(payload, 8); append_i32(payload, 0); append_fname(payload, 12);
    // Description: FString value.
    Bytes text_value; append_fstring(text_value, "Fixture value");
    append_fname(payload, 19); append_fname(payload, 20);
    append_i32(payload, static_cast<std::int32_t>(text_value.size())); append_i32(payload, 0);
    payload.insert(payload.end(), text_value.begin(), text_value.end());
    // Elapsed: signed 64-bit value.
    append_fname(payload, 21); append_fname(payload, 22);
    append_i32(payload, 8); append_i32(payload, 0); append_u64(payload, 0x0102030405060708ull);
    // HighScore: unsigned 64-bit value.
    append_fname(payload, 23); append_fname(payload, 24);
    append_i32(payload, 8); append_i32(payload, 0); append_u64(payload, 0xA1B2C3D4E5F60718ull);
    // Gamma: IEEE-754 binary64, 3.25.
    append_fname(payload, 25); append_fname(payload, 26);
    append_i32(payload, 8); append_i32(payload, 0); append_u64(payload, 0x400A000000000000ull);
    // ViewRotation: UE3 Rotator is three signed 32-bit angle units.
    append_fname(payload, 27); append_fname(payload, 8);
    append_i32(payload, 12); append_i32(payload, 0); append_fname(payload, 28);
    append_i32(payload, 65536); append_i32(payload, -32768); append_i32(payload, 16384);
    append_fname(payload, 0);  // None terminator
    payload.insert(payload.end(), {'N', 'A', 'T', 'V'}); // Unparsed native tail.
    return payload;
}

Bytes zlib_compress(const Bytes& input) {
    uLongf output_size = compressBound(static_cast<uLong>(input.size()));
    Bytes compressed(static_cast<std::size_t>(output_size));
    const int result = compress2(
        reinterpret_cast<Bytef*>(compressed.data()), &output_size,
        reinterpret_cast<const Bytef*>(input.data()),
        static_cast<uLong>(input.size()), Z_DEFAULT_COMPRESSION);
    require(result == Z_OK, "zlib fixture compression failed");
    compressed.resize(static_cast<std::size_t>(output_size));
    return compressed;
}

struct Fixture {
    Bytes file;
    Bytes virtual_payload;
};

Fixture build_zlib_fixture(bool invalid_import_name = false, bool use_lzo = false,
                               std::size_t extra_payload_bytes = 0u) {
    const std::array<std::string, 3> names{"None", "Class", "Core"};
    Bytes name_table;
    for (const auto& name : names) {
        append_fstring(name_table, name);
        for (int i = 0; i < 8; ++i) name_table.push_back(0u);
    }

    Bytes imports;
    append_i32(imports, invalid_import_name ? 99 : 2);  // ClassPackage index
    append_i32(imports, 0);                             // ClassPackage number
    append_i32(imports, 1);                             // ClassName index
    append_i32(imports, 0);                             // ClassName number
    append_i32(imports, 0);                             // PackageIndex
    append_i32(imports, 0);                             // ObjectName index
    append_i32(imports, 0);                             // ObjectName number

    Bytes virtual_payload = name_table;
    virtual_payload.insert(virtual_payload.end(), imports.begin(), imports.end());
    virtual_payload.insert(virtual_payload.end(), extra_payload_bytes, 0x5Au);
    const std::uint32_t name_offset = 129u;
    const std::uint32_t import_offset =
        name_offset + static_cast<std::uint32_t>(name_table.size());
    const std::uint32_t export_offset =
        import_offset + static_cast<std::uint32_t>(imports.size());

    constexpr std::uint32_t block_size = 4096u;
    std::vector<Bytes> compressed_blocks;
    std::uint64_t compressed_total = 0u;
    for (std::size_t offset = 0u; offset < virtual_payload.size(); offset += block_size) {
        const auto amount = std::min<std::size_t>(
            block_size, virtual_payload.size() - offset);
        Bytes input(virtual_payload.begin() + static_cast<std::ptrdiff_t>(offset),
                    virtual_payload.begin() + static_cast<std::ptrdiff_t>(offset + amount));
        Bytes compressed;
        if (use_lzo) {
            compressed.resize(lzokay::compress_worst_size(input.size()));
            std::size_t compressed_size = compressed.size();
            lzokay::Dict<> dictionary;
            const auto result = lzokay::compress(
                input.data(), input.size(),
                compressed.data(), compressed.size(), compressed_size, dictionary);
            require(result == lzokay::EResult::Success, "LZO fixture compression failed");
            compressed.resize(compressed_size);
        } else {
            compressed = zlib_compress(input);
        }
        compressed_total += compressed.size();
        compressed_blocks.push_back(std::move(compressed));
    }
    const auto block_count = static_cast<std::uint32_t>(compressed_blocks.size());
    const auto compressed_total_u32 = static_cast<std::uint32_t>(compressed_total);
    constexpr std::uint32_t physical_chunk_offset = 145u;
    const std::uint32_t chunk_physical_size =
        16u + block_count * 8u + compressed_total_u32;

    Bytes prefix(physical_chunk_offset, 0u);
    write_u32(prefix, 0u, 0x9E2A83C1u);
    write_u16(prefix, 4u, 868u);
    write_u16(prefix, 6u, 3u);
    std::size_t cursor = 8u;
    auto put = [&](std::uint32_t value) {
        write_u32(prefix, cursor, value);
        cursor += 4u;
    };

    put(129u);                     // HeadersSize
    put(5u);                        // FString length including ANSI terminator
    std::copy_n("None\0", 5u, prefix.begin() + static_cast<std::ptrdiff_t>(cursor));
    cursor += 5u;
    put(0u);                        // PackageFlags
    put(static_cast<std::uint32_t>(names.size()));
    put(name_offset);
    put(0u);                        // ExportCount
    put(export_offset);
    put(1u);                        // ImportCount
    put(import_offset);
    put(0u);                        // DependsOffset
    put(0u);                        // ImportExportGuidsOffset
    put(0u);                        // ImportGuidsCount
    put(0u);                        // ExportGuidsCount
    put(0u);                        // ThumbnailTableOffset
    cursor += 16u;                  // PackageGuid
    put(1u);                        // GenerationCount
    put(0u);                        // Generation export count
    put(static_cast<std::uint32_t>(names.size()));
    put(0u);                        // Generation net object count
    put(12046u);                    // EngineVersion
    put(136u);                      // CookerVersion
    put(use_lzo ? 2u : 1u);        // CompressionFlags: LZO1X or zlib
    put(1u);                        // CompressedChunksCount

    // The UE3 summary stores the physical and virtual range of each compressed chunk.
    put(name_offset);
    put(static_cast<std::uint32_t>(virtual_payload.size()));
    put(physical_chunk_offset);
    put(chunk_physical_size);
    put(0u);                         // U3unk60
    require(cursor <= prefix.size(), "synthetic package summary exceeds prefix");

    Bytes file = prefix;
    append_u32(file, 0x9E2A83C1u);   // compressed chunk tag
    append_u32(file, block_size);
    append_u32(file, compressed_total_u32);
    append_u32(file, static_cast<std::uint32_t>(virtual_payload.size()));
    for (std::size_t index = 0u; index < compressed_blocks.size(); ++index) {
        const auto offset = index * block_size;
        const auto amount = std::min<std::size_t>(
            block_size, virtual_payload.size() - offset);
        append_u32(file, static_cast<std::uint32_t>(compressed_blocks[index].size()));
        append_u32(file, static_cast<std::uint32_t>(amount));
    }
    for (const auto& block : compressed_blocks) {
        file.insert(file.end(), block.begin(), block.end());
    }
    require(file.size() == prefix.size() + chunk_physical_size,
            "synthetic compressed chunk size mismatch");
    return {std::move(file), std::move(virtual_payload)};
}

Fixture build_zlib_export_fixture(
    std::int32_t class_index = -1,
    std::int32_t dependency_index = -1,
    std::uint16_t file_version = 868u,
    std::uint16_t licensee_version = 3u,
    std::vector<std::string> names = {"None", "Class", "Core"},
    Bytes serial_data = {'D', 'A', 'T', 'A'}) {
    Bytes name_table;
    for (const auto& name : names) {
        append_fstring(name_table, name);
        append_u64(name_table, 0u);
    }

    Bytes imports;
    append_i32(imports, 2);
    append_i32(imports, 0);
    append_i32(imports, 1);
    append_i32(imports, 0);
    append_i32(imports, 0);
    append_i32(imports, 0);
    append_i32(imports, 0);

    const std::uint32_t name_offset = 129u;
    const std::uint32_t import_offset =
        name_offset + static_cast<std::uint32_t>(name_table.size());
    const std::uint32_t export_offset =
        import_offset + static_cast<std::uint32_t>(imports.size());
    constexpr std::uint32_t export_record_size = 68u;
    const std::uint32_t depends_offset = export_offset + export_record_size;
    const std::uint32_t serial_offset = depends_offset + 8u;

    Bytes export_record;
    append_i32(export_record, class_index);
    append_i32(export_record, 0);   // SuperIndex
    append_i32(export_record, 0);   // PackageIndex
    append_i32(export_record, 2);   // ObjectName FName index
    append_i32(export_record, 0);   // ObjectName FName number
    append_i32(export_record, 0);   // Archetype
    append_u32(export_record, 0x11u); // ObjectFlags
    append_u32(export_record, 0x55667788u); // ObjectFlags2 (upper DWORD of 64-bit flags)
    append_i32(export_record, static_cast<std::int32_t>(serial_data.size()));
    append_i32(export_record, static_cast<std::int32_t>(serial_offset));
    append_u32(export_record, 1u);  // ExportFlags
    append_i32(export_record, 0);   // NetObjectCount length
    for (std::uint8_t value = 0u; value < 16u; ++value) {
        export_record.push_back(value);
    }
    append_i32(export_record, 0x1234); // U3unk6C
    require(export_record.size() == export_record_size,
            "synthetic FObjectExport size mismatch");

    Bytes depends_data;
    append_i32(depends_data, 1);
    append_i32(depends_data, dependency_index);
    Bytes virtual_payload = name_table;
    virtual_payload.insert(virtual_payload.end(), imports.begin(), imports.end());
    virtual_payload.insert(virtual_payload.end(), export_record.begin(), export_record.end());
    virtual_payload.insert(virtual_payload.end(), depends_data.begin(), depends_data.end());
    virtual_payload.insert(virtual_payload.end(), serial_data.begin(), serial_data.end());

    const Bytes compressed = zlib_compress(virtual_payload);
    constexpr std::uint32_t physical_chunk_offset = 145u;
    const std::uint32_t chunk_physical_size =
        24u + static_cast<std::uint32_t>(compressed.size());

    Bytes prefix(physical_chunk_offset, 0u);
    write_u32(prefix, 0u, 0x9E2A83C1u);
    write_u16(prefix, 4u, file_version);
    write_u16(prefix, 6u, licensee_version);
    std::size_t cursor = 8u;
    auto put = [&](std::uint32_t value) {
        write_u32(prefix, cursor, value);
        cursor += 4u;
    };

    put(serial_offset); // HeadersSize: end of the dependency table
    put(5u); // PackageGroup FString length
    std::copy_n("None\0", 5u, prefix.begin() + static_cast<std::ptrdiff_t>(cursor));
    cursor += 5u;
    put(0u); // PackageFlags
    put(static_cast<std::uint32_t>(names.size()));
    put(name_offset);
    put(1u); // ExportCount
    put(export_offset);
    put(1u); // ImportCount
    put(import_offset);
    put(depends_offset);
    put(0u); // ImportExportGuidsOffset
    put(0u); // ImportGuidsCount
    put(0u); // ExportGuidsCount
    put(0u); // ThumbnailTableOffset
    cursor += 16u; // PackageGuid
    put(1u); // GenerationCount
    put(1u); // Generation export count
    put(static_cast<std::uint32_t>(names.size()));
    put(0u); // Generation NetObjectCount
    put(12046u); // EngineVersion
    put(136u); // CookerVersion
    put(1u); // CompressionFlags: zlib
    put(1u); // CompressedChunksCount
    put(name_offset);
    put(static_cast<std::uint32_t>(virtual_payload.size()));
    put(physical_chunk_offset);
    put(chunk_physical_size);
    put(0u); // U3unk60
    require(cursor <= prefix.size(), "export fixture summary exceeds physical prefix");

    Bytes file = prefix;
    append_u32(file, 0x9E2A83C1u);
    append_u32(file, 4096u);
    append_u32(file, static_cast<std::uint32_t>(compressed.size()));
    append_u32(file, static_cast<std::uint32_t>(virtual_payload.size()));
    append_u32(file, static_cast<std::uint32_t>(compressed.size()));
    append_u32(file, static_cast<std::uint32_t>(virtual_payload.size()));
    file.insert(file.end(), compressed.begin(), compressed.end());
    return {std::move(file), std::move(virtual_payload)};
}


Fixture build_outlast_lzo_metadata_fixture() {
    Bytes prefix(145u, 0u);
    write_u32(prefix, 0u, 0x9E2A83C1u);
    write_u16(prefix, 4u, 868u);
    write_u16(prefix, 6u, 3u);
    std::size_t cursor = 8u;
    auto put = [&](std::uint32_t value) {
        write_u32(prefix, cursor, value);
        cursor += 4u;
    };

    put(131051u);
    put(5u);
    std::copy_n("None\0", 5u, prefix.begin() + static_cast<std::ptrdiff_t>(cursor));
    cursor += 5u;
    put(0x62A80008u);  // PackageFlags observed in the supplied Core.upk
    put(821u);         // NameCount
    put(129u);         // NameOffset
    put(1530u);        // ExportCount
    put(20891u);       // ExportOffset
    put(18u);          // ImportCount
    put(20387u);       // ImportOffset
    put(124931u);      // DependsOffset
    put(131051u);      // ImportExportGuidsOffset
    put(0u);           // ImportGuidsCount
    put(0u);           // ExportGuidsCount
    put(0u);           // ThumbnailTableOffset
    cursor += 16u;     // PackageGuid
    put(1u);           // GenerationCount
    put(1530u);         // Generation export count
    put(821u);          // Generation name count
    put(1549u);         // Generation net object count
    put(12046u);        // EngineVersion
    put(136u);          // CookerVersion
    put(2u);            // CompressionFlags: LZO1X
    put(1u);            // CompressedChunksCount

    put(129u);
    put(219916u);
    put(145u);
    put(59106u);
    put(0xC082C6B6u);               // U3unk60 observed in Core.upk
    require(cursor == 137u, "Outlast Core.upk summary fields are not aligned as expected");

    Bytes file = prefix;
    append_u32(file, 0x9E2A83C1u);
    append_u32(file, 131072u);
    append_u32(file, 59074u);
    append_u32(file, 219916u);
    append_u32(file, 27437u);
    append_u32(file, 131072u);
    append_u32(file, 31637u);
    append_u32(file, 88844u);
    file.resize(file.size() + 59074u, 0u);
    require(file.size() == 59251u, "Core.upk metadata fixture has an incorrect physical size");
    return {std::move(file), {}};
}

class TemporaryPackage final {
public:
    explicit TemporaryPackage(const Bytes& bytes) {
        static std::uint64_t sequence = 0u;
        path_ = std::filesystem::temp_directory_path() /
            ("oagin-outlast-ue3-test-" + std::to_string(++sequence) + ".upk");
        std::ofstream stream(path_, std::ios::binary | std::ios::trunc);
        require(static_cast<bool>(stream), "could not create temporary UPK fixture");
        stream.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        require(static_cast<bool>(stream), "could not write temporary UPK fixture");
    }

    ~TemporaryPackage() {
        std::error_code error;
        std::filesystem::remove(path_, error);
    }

    const std::filesystem::path& path() const noexcept { return path_; }

private:
    std::filesystem::path path_;
};

void test_zlib_package_summary_and_tables() {
    const auto fixture = build_zlib_fixture();
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    require(reader.summary().file_version == 868u, "wrong UE3 version");
    require(reader.summary().licensee_version == 3u, "wrong licensee version");
    require(reader.summary().compression_flags == 1u, "wrong compression flags");
    require(reader.summary().chunks.size() == 1u, "wrong compressed chunk count");

    const auto decoded = reader.read_at(129u, fixture.virtual_payload.size());
    require(decoded == fixture.virtual_payload, "logical package read returned different bytes");

    const auto names = reader.read_name_table();
    require(names.size() == 3u, "wrong FName table count");
    require(names[0].value == "None" && names[1].value == "Class" &&
            names[2].value == "Core", "FName table contents differ");

    const auto imports = reader.read_import_table(names);
    require(imports.size() == 1u, "wrong import table count");
    require(imports[0].class_package == "Core", "wrong import class package");
    require(imports[0].class_name == "Class", "wrong import class name");
    require(imports[0].object_name == "None", "wrong import object name");
    require(imports[0].package_index == 0, "wrong import package index");
}

void test_lzo_package_summary_and_tables() {
    const auto fixture = build_zlib_fixture(false, true);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    require(reader.summary().compression_flags == 2u, "wrong LZO compression flags");
    const auto decoded = reader.read_at(129u, fixture.virtual_payload.size());
    require(decoded == fixture.virtual_payload, "native LZO read returned different bytes");
    const auto verification = reader.verify_all_blocks();
    require(verification.verified_block_count == 1u,
            "full LZO verification did not visit the package block");
    require(verification.verified_uncompressed_bytes == fixture.virtual_payload.size(),
            "full LZO verification byte count differs from the fixture");

    const auto names = reader.read_name_table();
    const auto imports = reader.read_import_table(names);
    require(names.size() == 3u && names[2].value == "Core", "LZO FName parsing failed");
    require(imports.size() == 1u && imports[0].class_package == "Core",
            "LZO import table parsing failed");
}

void test_lzo_full_multiblock_verification() {
    const auto fixture = build_zlib_fixture(false, true, 10'000u);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    require(reader.summary().chunks.size() == 1u, "multi-block LZO fixture has wrong chunk count");
    require(reader.summary().chunks.front().blocks.size() > 1u,
            "multi-block LZO fixture did not create multiple blocks");
    const auto verification = reader.verify_all_blocks();
    require(verification.verified_block_count == reader.summary().chunks.front().blocks.size(),
            "full-block verifier skipped an LZO block");
    require(verification.verified_uncompressed_bytes == fixture.virtual_payload.size(),
            "multi-block LZO verification byte count differs from the fixture");

    const auto decoded = reader.read_at(129u, fixture.virtual_payload.size());
    require(decoded == fixture.virtual_payload,
            "logical read across multiple independently compressed LZO blocks failed");
}

void test_recognizes_real_outlast_lzo_chunk_map_without_decoding_game_data() {
    const auto fixture = build_outlast_lzo_metadata_fixture();
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    require(reader.summary().file_version == 868u, "wrong Core.upk file version");
    require(reader.summary().licensee_version == 3u, "wrong Core.upk licensee version");
    require(reader.summary().compression_flags == 2u, "Core.upk is not marked LZO");
    require(reader.summary().u3_unk60 == 0xC082C6B6u, "wrong Core.upk trailing summary value");
    require(reader.summary().chunks.size() == 1u, "wrong Core.upk chunk count");
    const auto& chunk = reader.summary().chunks.front();
    require(chunk.uncompressed_offset == 129u, "wrong Core.upk virtual chunk offset");
    require(chunk.uncompressed_size == 219916u, "wrong Core.upk uncompressed chunk size");
    require(chunk.physical_offset == 145u, "wrong Core.upk physical chunk offset");
    require(chunk.physical_size == 59106u, "wrong Core.upk physical chunk size");
    require(chunk.block_size == 131072u, "wrong Core.upk LZO block size");
    require(chunk.blocks.size() == 2u, "wrong Core.upk LZO block count");

    bool lzo_reported = false;
    try {
        (void)reader.verify_all_blocks();
    } catch (const outlast::ue3::PackageError& error) {
        lzo_reported = std::string(error.what()).find("LZO1X") != std::string::npos;
    }
    require(lzo_reported,
            "full-block verification did not attempt to decode the placeholder LZO payload");
}


void test_ue3_export_records_and_serial_data() {
    const auto fixture = build_zlib_export_fixture();
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto names = reader.read_name_table();
    const auto imports = reader.read_import_table(names);
    const auto exports = reader.read_export_table(names);
    const auto dependencies = reader.read_dependency_table();

    require(imports.size() == 1u, "wrong import count in export fixture");
    require(exports.size() == 1u, "wrong export count");
    const auto& item = exports.front();
    require(item.class_index == -1, "wrong export ClassIndex");
    require(item.object_name == "Core", "wrong export object name");
    require(item.object_flags == 0x11u, "wrong export ObjectFlags");
    const std::uint64_t combined_flags =
        (static_cast<std::uint64_t>(item.object_flags2) << 32u) | item.object_flags;
    require(combined_flags == 0x5566778800000011ull,
            "UE3 ObjectFlags/ObjectFlags2 pair was not preserved as a 64-bit flag value");
    require(item.serial_size == 4, "wrong export SerialSize");
    const auto serial = reader.read_at(static_cast<std::uint32_t>(item.serial_offset),
                                       static_cast<std::size_t>(item.serial_size));
    require(serial == Bytes({'D', 'A', 'T', 'A'}), "wrong export serial payload");
    require(item.export_flags == 1u, "wrong export flags");
    require(item.net_object_counts.empty(), "unexpected NetObjectCount entries");
    for (std::uint8_t value = 0u; value < 16u; ++value) {
        require(item.package_guid[value] == value, "wrong export package GUID");
    }
    require(item.u3_unk6c == 0x1234, "wrong UE3 export trailing field");
    require(dependencies.entries.size() == 1u, "wrong dependency entry count");
    require(dependencies.entries[0].export_index == 0u, "wrong dependency export index");
    require(dependencies.entries[0].package_indices == std::vector<std::int32_t>{-1},
            "wrong dependency package reference");
    require(dependencies.bytes_consumed == 8u, "wrong dependency table byte count");
    require(dependencies.trailing_header_bytes == 0u, "unexpected trailing dependency header bytes");
}


void test_outlast_860_2_export_and_dependency_tables() {
    const auto fixture = build_zlib_export_fixture(-1, -1, 860u, 2u);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    require(reader.summary().file_version == 860u,
            "860/2 fixture file version was not preserved");
    require(reader.summary().licensee_version == 2u,
            "860/2 fixture licensee version was not preserved");

    const auto names = reader.read_name_table();
    const auto imports = reader.read_import_table(names);
    const auto exports = reader.read_export_table(names);
    const auto dependencies = reader.read_dependency_table();
    const auto graph = outlast::ue3::build_package_object_graph(
        reader.summary(), imports, exports, dependencies);

    require(names.size() == 3u && names[2].value == "Core",
            "860/2 FName table parsing failed");
    require(imports.size() == 1u && imports[0].class_package == "Core",
            "860/2 import table parsing failed");
    require(exports.size() == 1u && exports[0].object_name == "Core",
            "860/2 export table parsing failed");
    require(exports[0].object_flags == 0x11u &&
            exports[0].object_flags2 == 0x55667788u,
            "860/2 split object flags were not preserved");
    require(exports[0].serial_size == 4 && exports[0].export_flags == 1u,
            "860/2 serial/export metadata was not parsed");
    require(exports[0].u3_unk6c == 0x1234,
            "860/2 trailing export field was not parsed");
    require(dependencies.entries.size() == 1u &&
            dependencies.entries[0].package_indices == std::vector<std::int32_t>{-1},
            "860/2 DependsMap table parsing failed");
    require(dependencies.bytes_consumed == 8u &&
            dependencies.trailing_header_bytes == 0u,
            "860/2 DependsMap byte accounting is incorrect");
    require(graph.import_node_count == 1u && graph.export_node_count == 1u &&
            graph.edges.size() == 2u,
            "860/2 package-local object graph construction failed");
}

void test_ue3_tagged_property_headers_and_native_tail() {
    const std::vector<std::string> names{
        "None", "Class", "Core", "Health", "IntProperty", "bAlive",
        "BoolProperty", "Tint", "StructProperty", "Vector", "Mode",
        "ByteProperty", "EMode", "Speed", "FloatProperty", "Target",
        "ObjectProperty", "StateName", "NameProperty", "Description",
        "StrProperty", "Elapsed", "Int64Property", "HighScore",
        "QWordProperty", "Gamma", "DoubleProperty", "ViewRotation", "Rotator"};
    const auto serial = build_tagged_property_payload();
    const auto fixture = build_zlib_export_fixture(
        -1, -1, 868u, 3u, names, serial);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto name_table = reader.read_name_table();
    const auto exports = reader.read_export_table(name_table);
    const auto block = reader.read_tagged_properties(exports.front(), name_table);
    const auto serial_offset = static_cast<std::uint64_t>(exports.front().serial_offset);

    require(block.serial_offset == serial_offset &&
            block.serial_size == serial.size(),
            "tagged-property block did not expose its absolute serial range");
    require(block.terminator_offset == serial_offset + serial.size() - 12u &&
            block.native_tail_offset == serial_offset + serial.size() - 4u,
            "tagged-property block did not expose the None/native-tail boundaries");
    require(block.properties[0].tag_offset == serial_offset &&
            block.properties[0].tag_header_size == 24u &&
            block.properties[0].value_offset == serial_offset + 24u,
            "IntProperty tag/value offsets are incorrect");
    require(block.properties[1].tag_offset == serial_offset + 28u &&
            block.properties[1].tag_header_size == 25u &&
            block.properties[1].value_offset == serial_offset + 53u,
            "BoolProperty inline-header offsets are incorrect");
    require(block.properties[2].tag_offset == serial_offset + 53u &&
            block.properties[2].tag_header_size == 32u &&
            block.properties[2].value_offset == serial_offset + 85u,
            "StructProperty extended-header offsets are incorrect");
    require(block.properties[3].tag_offset == serial_offset + 97u &&
            block.properties[3].tag_header_size == 32u &&
            block.properties[3].value_offset == serial_offset + 129u,
            "ByteProperty enum-header offsets are incorrect");

    require(block.properties.size() == 12u,
            "tagged-property parser returned the wrong property count");
    require(block.properties[0].name == "Health" &&
            block.properties[0].type == "IntProperty" &&
            block.properties[0].data_size == 4 &&
            block.properties[0].value_bytes == Bytes({100u, 0u, 0u, 0u}) &&
            std::get<std::int32_t>(block.properties[0].decoded_value) == 100,
            "IntProperty metadata/raw bytes/decoded value were not preserved");

    require(block.properties[1].name == "bAlive" &&
            block.properties[1].type == "BoolProperty" &&
            block.properties[1].has_bool_value &&
            block.properties[1].bool_value == 1u &&
            std::get<bool>(block.properties[1].decoded_value) &&
            block.properties[1].value_bytes.empty(),
            "BoolProperty header value was not decoded");

    require(block.properties[2].name == "Tint" &&
            block.properties[2].type == "StructProperty" &&
            block.properties[2].struct_name == "Vector" &&
            block.properties[2].value_bytes.size() == 12u,
            "Vector StructProperty metadata/raw byte preservation failed");
    const auto vector = std::get<outlast::ue3::PropertyVector3>(
        block.properties[2].decoded_value);
    require(vector.x == 1.0f && vector.y == -2.0f && vector.z == 3.5f,
            "UE3 Vector StructProperty components were not decoded");

    require(block.properties[3].name == "Mode" &&
            block.properties[3].type == "ByteProperty" &&
            block.properties[3].enum_name == "EMode" &&
            block.properties[3].value_bytes == Bytes({2u}),
            "ByteProperty enum metadata/raw bytes were not preserved");
    const auto byte_enum = std::get<outlast::ue3::PropertyByteEnumValue>(
        block.properties[3].decoded_value);
    require(byte_enum.enum_name == "EMode" &&
            byte_enum.enum_name_number == 0 &&
            byte_enum.value == 2u,
            "ByteProperty enum name and numeric value were not decoded together");
    require(std::get<float>(block.properties[4].decoded_value) == 1.5f,
            "FloatProperty binary32 value was not decoded");
    require(std::get<outlast::ue3::PropertyObjectReference>(
                block.properties[5].decoded_value).package_index == -1,
            "ObjectProperty signed import reference was not decoded");
    const auto name_value = std::get<outlast::ue3::PropertyNameValue>(
        block.properties[6].decoded_value);
    require(name_value.index == 12u && name_value.number == 0 &&
            name_value.resolved_name == "EMode",
            "NameProperty FName index/suffix/name were not decoded together");
    require(std::get<std::string>(block.properties[7].decoded_value) == "Fixture value",
            "StrProperty FString value was not decoded");
    require(std::get<std::int64_t>(block.properties[8].decoded_value) == 0x0102030405060708ll,
            "Int64Property value was not decoded");
    require(std::get<std::uint64_t>(block.properties[9].decoded_value) == 0xA1B2C3D4E5F60718ull,
            "QWordProperty value was not decoded");
    require(block.properties[10].type == "DoubleProperty" &&
            std::get<double>(block.properties[10].decoded_value) == 3.25,
            "DoubleProperty value was not decoded");
    require(block.properties[11].name == "ViewRotation" &&
            block.properties[11].type == "StructProperty" &&
            block.properties[11].struct_name == "Rotator" &&
            block.properties[11].value_bytes.size() == 12u,
            "Rotator StructProperty metadata/raw byte preservation failed");
    const auto rotator = std::get<outlast::ue3::PropertyRotator>(
        block.properties[11].decoded_value);
    require(rotator.pitch == 65536 && rotator.yaw == -32768 && rotator.roll == 16384,
            "UE3 Rotator StructProperty components were not decoded");

    require(block.bytes_consumed + block.trailing_native_bytes.size() == serial.size(),
            "tagged-property block byte accounting is not exact");
    require(block.trailing_native_bytes == Bytes({'N', 'A', 'T', 'V'}),
            "tagged-property parser did not preserve the trailing native data");
    const auto fixture_860_2 = build_zlib_export_fixture(
        -1, -1, 860u, 2u, names, serial);
    TemporaryPackage file_860_2(fixture_860_2.file);
    outlast::ue3::PackageReader reader_860_2(file_860_2.path());
    const auto names_860_2 = reader_860_2.read_name_table();
    const auto exports_860_2 = reader_860_2.read_export_table(names_860_2);
    const auto block_860_2 = reader_860_2.read_tagged_properties(
        exports_860_2.front(), names_860_2);
    require(block_860_2.serial_offset ==
                static_cast<std::uint64_t>(exports_860_2.front().serial_offset) &&
            block_860_2.serial_size == serial.size() &&
            block_860_2.properties[2].tag_header_size == 32u &&
            block_860_2.properties[2].value_offset ==
                block_860_2.serial_offset + 85u &&
            block_860_2.terminator_offset ==
                block_860_2.serial_offset + serial.size() - 12u &&
            block_860_2.native_tail_offset ==
                block_860_2.serial_offset + serial.size() - 4u,
            "UE3 860/2 tagged-property source offsets are incorrect");
    require(block_860_2.properties.size() == 12u &&
            block_860_2.properties[1].has_bool_value &&
            std::get<float>(block_860_2.properties[4].decoded_value) == 1.5f &&
            std::get<outlast::ue3::PropertyObjectReference>(
                block_860_2.properties[5].decoded_value).package_index == -1 &&
            std::get<std::string>(block_860_2.properties[7].decoded_value) == "Fixture value" &&
            block_860_2.properties[2].struct_name == "Vector" &&
            block_860_2.properties[3].enum_name == "EMode",
            "UE3 860/2 tagged-property dialect parsing failed");
    require(block_860_2.trailing_native_bytes == Bytes({'N', 'A', 'T', 'V'}),
            "UE3 860/2 parser did not preserve the native data tail");

    // The normal parser must not silently skip an unknown serial prefix.
    // The diagnostic probe may report a candidate only after the remaining
    // stream passes the complete strict parser and its None terminator checks.
    Bytes prefixed_serial(12u, 0xA5u);
    prefixed_serial.insert(prefixed_serial.end(), serial.begin(), serial.end());
    const auto prefixed_fixture = build_zlib_export_fixture(
        -1, -1, 868u, 3u, names, prefixed_serial);
    TemporaryPackage prefixed_file(prefixed_fixture.file);
    outlast::ue3::PackageReader prefixed_reader(prefixed_file.path());
    const auto prefixed_names = prefixed_reader.read_name_table();
    const auto prefixed_exports = prefixed_reader.read_export_table(prefixed_names);
    bool strict_start_rejected = false;
    try {
        (void)prefixed_reader.read_tagged_properties(
            prefixed_exports.front(), prefixed_names);
    } catch (const outlast::ue3::PackageError&) {
        strict_start_rejected = true;
    }
    require(strict_start_rejected,
            "Strict tagged-property parser silently skipped an unknown serial prefix");
    const auto prefix_candidates =
        prefixed_reader.probe_tagged_property_prefixes(
            prefixed_exports.front(), prefixed_names, 32u);
    const auto prefix_match = std::find_if(
        prefix_candidates.begin(), prefix_candidates.end(),
        [](const outlast::ue3::TaggedPropertyPrefixCandidate& candidate) {
            return candidate.prefix_bytes == 12u;
        });
    require(prefix_match != prefix_candidates.end() &&
            prefix_match->property_count == 12u &&
            prefix_match->trailing_native_bytes == 4u,
            "Diagnostic property-prefix probe did not identify the fully valid 12-byte prefixed fixture");
    const auto vector_860_2 = std::get<outlast::ue3::PropertyVector3>(
        block_860_2.properties[2].decoded_value);
    const auto rotator_860_2 = std::get<outlast::ue3::PropertyRotator>(
        block_860_2.properties[11].decoded_value);
    require(vector_860_2.x == 1.0f && vector_860_2.y == -2.0f && vector_860_2.z == 3.5f &&
            rotator_860_2.pitch == 65536 && rotator_860_2.yaw == -32768 &&
            rotator_860_2.roll == 16384,
            "UE3 860/2 Vector/Rotator struct decoding failed");
}

void test_tagged_property_parser_rejects_malformed_serial_data() {
    const std::vector<std::string> names{
        "None", "Class", "Core", "Health", "IntProperty"};
    const auto parse = [&](Bytes serial) {
        const auto fixture = build_zlib_export_fixture(
            -1, -1, 868u, 3u, names, std::move(serial));
        TemporaryPackage file(fixture.file);
        outlast::ue3::PackageReader reader(file.path());
        const auto name_table = reader.read_name_table();
        const auto exports = reader.read_export_table(name_table);
        (void)reader.read_tagged_properties(exports.front(), name_table);
    };

    Bytes invalid_name;
    append_fname(invalid_name, 99);
    append_fname(invalid_name, 0);
    append_i32(invalid_name, 0);
    append_i32(invalid_name, 0);
    invalid_name.push_back(0u);
    append_fname(invalid_name, 0);

    bool rejected_name = false;
    try {
        parse(invalid_name);
    } catch (const outlast::ue3::PackageError&) {
        rejected_name = true;
    }
    require(rejected_name, "tagged-property parser accepted an invalid property FName");

    Bytes negative_size;
    append_fname(negative_size, 3);
    append_fname(negative_size, 4);
    append_i32(negative_size, -1);
    append_i32(negative_size, 0);
    append_fname(negative_size, 0);

    bool rejected_size = false;
    try {
        parse(negative_size);
    } catch (const outlast::ue3::PackageError&) {
        rejected_size = true;
    }
    require(rejected_size, "tagged-property parser accepted a negative DataSize");

    Bytes missing_terminator;
    append_fname(missing_terminator, 3);
    append_fname(missing_terminator, 4);
    append_i32(missing_terminator, 0);
    append_i32(missing_terminator, 0);

    bool rejected_terminator = false;
    try {
        parse(missing_terminator);
    } catch (const outlast::ue3::PackageError&) {
        rejected_terminator = true;
    }
    require(rejected_terminator, "tagged-property parser accepted a missing None terminator");
}

void test_struct_property_decoding_is_conservative_for_unknown_layouts() {
    const auto parse = [](std::int32_t struct_name_index, Bytes value) {
        const std::vector<std::string> names{
            "None", "Class", "Core", "Position", "StructProperty", "Vector", "UnknownStruct"};
        Bytes serial;
        append_fname(serial, 3); // Position
        append_fname(serial, 4); // StructProperty
        append_i32(serial, static_cast<std::int32_t>(value.size()));
        append_i32(serial, 0);
        append_fname(serial, struct_name_index);
        serial.insert(serial.end(), value.begin(), value.end());
        append_fname(serial, 0);

        const auto fixture = build_zlib_export_fixture(-1, -1, 868u, 3u, names, std::move(serial));
        TemporaryPackage file(fixture.file);
        outlast::ue3::PackageReader reader(file.path());
        const auto name_table = reader.read_name_table();
        const auto exports = reader.read_export_table(name_table);
        return reader.read_tagged_properties(exports.front(), name_table);
    };

    const auto wrong_width = parse(5, Bytes({1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u}));
    require(wrong_width.properties.size() == 1u &&
            std::holds_alternative<std::monostate>(wrong_width.properties.front().decoded_value) &&
            wrong_width.properties.front().value_bytes ==
                Bytes({1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u}),
            "Vector with an unverified width must remain byte-preserving and opaque");

    const auto unknown = parse(6, Bytes({1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u, 9u, 10u, 11u, 12u}));
    require(unknown.properties.size() == 1u &&
            std::holds_alternative<std::monostate>(unknown.properties.front().decoded_value) &&
            unknown.properties.front().value_bytes.size() == 12u,
            "Unknown StructProperty layout must remain byte-preserving and opaque");
}

void test_typed_property_values_reject_invalid_widths_and_references() {
    const auto rejects = [](const std::vector<std::string>& names, Bytes serial) {
        const auto fixture = build_zlib_export_fixture(-1, -1, 868u, 3u, names, std::move(serial));
        TemporaryPackage file(fixture.file);
        outlast::ue3::PackageReader reader(file.path());
        const auto name_table = reader.read_name_table();
        const auto exports = reader.read_export_table(name_table);
        try {
            (void)reader.read_tagged_properties(exports.front(), name_table);
        } catch (const outlast::ue3::PackageError&) {
            return true;
        }
        return false;
    };
    {
        const std::vector<std::string> names{"None", "Class", "Core", "Value", "IntProperty"};
        Bytes serial; append_fname(serial, 3); append_fname(serial, 4);
        append_i32(serial, 3); append_i32(serial, 0); serial.insert(serial.end(), {1u, 2u, 3u});
        append_fname(serial, 0);
        require(rejects(names, std::move(serial)), "IntProperty accepted the wrong byte width");
    }
    {
        const std::vector<std::string> names{"None", "Class", "Core", "Target", "ObjectProperty"};
        Bytes serial; append_fname(serial, 3); append_fname(serial, 4);
        append_i32(serial, 4); append_i32(serial, 0); append_i32(serial, -2);
        append_fname(serial, 0);
        require(rejects(names, std::move(serial)), "ObjectProperty accepted an invalid package index");
    }
    {
        const std::vector<std::string> names{"None", "Class", "Core", "State", "NameProperty"};
        Bytes serial; append_fname(serial, 3); append_fname(serial, 4);
        append_i32(serial, 8); append_i32(serial, 0); append_fname(serial, 99); append_fname(serial, 0);
        require(rejects(names, std::move(serial)), "NameProperty accepted an invalid FName index");
    }
    {
        const std::vector<std::string> names{"None", "Class", "Core", "DefaultClass", "ClassProperty"};
        Bytes serial; append_fname(serial, 3); append_fname(serial, 4);
        append_i32(serial, 3); append_i32(serial, 0); serial.insert(serial.end(), {1u, 2u, 3u});
        append_fname(serial, 0);
        require(rejects(names, std::move(serial)), "ClassProperty accepted the wrong byte width");
    }
    {
        const std::vector<std::string> names{"None", "Class", "Core", "DefaultClass", "ClassProperty"};
        Bytes serial; append_fname(serial, 3); append_fname(serial, 4);
        append_i32(serial, 4); append_i32(serial, 0); append_i32(serial, -2);
        append_fname(serial, 0);
        require(rejects(names, std::move(serial)), "ClassProperty accepted an invalid package index");
    }
    {
        const std::vector<std::string> names{"None", "Class", "Core", "Description", "StrProperty"};
        Bytes value; append_fstring(value, "fixture"); value.push_back(0x7Fu);
        Bytes serial; append_fname(serial, 3); append_fname(serial, 4);
        append_i32(serial, static_cast<std::int32_t>(value.size())); append_i32(serial, 0);
        serial.insert(serial.end(), value.begin(), value.end()); append_fname(serial, 0);
        require(rejects(names, std::move(serial)), "StrProperty accepted bytes after its FString terminator");
    }
}

void test_byte_property_without_enum_remains_plain_byte() {
    const std::vector<std::string> names{
        "None", "Class", "Core", "Mode", "ByteProperty"};
    Bytes serial;
    append_fname(serial, 3); // Mode
    append_fname(serial, 4); // ByteProperty
    append_i32(serial, 1);   // DataSize
    append_i32(serial, 0);   // ArrayIndex
    append_fname(serial, 0); // No enum: None
    serial.push_back(7u);
    append_fname(serial, 0); // None terminator

    const auto fixture = build_zlib_export_fixture(
        -1, -1, 868u, 3u, names, std::move(serial));
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto name_table = reader.read_name_table();
    const auto exports = reader.read_export_table(name_table);
    const auto block = reader.read_tagged_properties(exports.front(), name_table);
    require(block.properties.size() == 1u &&
            block.properties.front().enum_name == "None" &&
            std::holds_alternative<std::uint8_t>(block.properties.front().decoded_value) &&
            std::get<std::uint8_t>(block.properties.front().decoded_value) == 7u,
            "ByteProperty without an enum name did not remain a plain byte");
}

void test_uenum_native_tail_decoding() {
    using outlast::ue3::NameEntry;
    using outlast::ue3::PackageSummary;

    PackageSummary summary;
    summary.file_version = 868u;
    summary.licensee_version = 3u;
    summary.name_count = 3u;
    summary.import_count = 1u;
    summary.export_count = 2u;

    const std::vector<NameEntry> names{
        {0u, "None", 0u},
        {1u, "Ready", 0u},
        {2u, "State", 0u}
    };

    Bytes tail;
    append_i32(tail, -1); // UField::Next: import table entry 0.
    append_i32(tail, 2);  // TArray<FName>::ArrayNum.
    append_fname(tail, 1, 0);
    append_fname(tail, 2, 7);

    const auto decoded =
        outlast::ue3::decode_uenum_native_tail(tail, names, summary);
    require(decoded.next_field_package_index == -1,
            "UEnum native tail did not preserve its UField::Next reference");
    require(decoded.enumerators.size() == 2u,
            "UEnum native tail decoded the wrong number of enumerators");
    require(decoded.enumerators[0].resolved_name == "Ready" &&
            decoded.enumerators[0].index == 1u &&
            decoded.enumerators[0].number == 0,
            "UEnum first FName was not resolved through the package name table");
    require(decoded.enumerators[1].resolved_name == "State" &&
            decoded.enumerators[1].index == 2u &&
            decoded.enumerators[1].number == 7,
            "UEnum FName numeric suffix was not preserved separately");
    require(decoded.bytes_consumed == tail.size(),
            "UEnum native tail did not account for every serialized byte");

    Bytes empty_tail;
    append_i32(empty_tail, 0);
    append_i32(empty_tail, 0);
    const auto empty = outlast::ue3::decode_uenum_native_tail(
        empty_tail, names, summary);
    require(empty.enumerators.empty() && empty.next_field_package_index == 0,
            "empty UEnum native tail was not decoded");

    const auto rejects = [&names, &summary](const Bytes& bytes,
                                            const char* message) {
        bool rejected = false;
        try {
            (void)outlast::ue3::decode_uenum_native_tail(bytes, names, summary);
        } catch (const outlast::ue3::PackageError&) {
            rejected = true;
        }
        require(rejected, message);
    };

    Bytes invalid_next;
    append_i32(invalid_next, 3); // Export index 2 is outside this package.
    append_i32(invalid_next, 0);
    rejects(invalid_next, "UEnum decoder accepted an out-of-range Next reference");

    Bytes negative_count;
    append_i32(negative_count, 0);
    append_i32(negative_count, -1);
    rejects(negative_count, "UEnum decoder accepted a negative TArray count");

    Bytes excessive_count;
    append_i32(excessive_count, 0);
    append_i32(excessive_count, 65537);
    rejects(excessive_count, "UEnum decoder accepted an excessive TArray count");

    Bytes truncated_name;
    append_i32(truncated_name, 0);
    append_i32(truncated_name, 1);
    append_i32(truncated_name, 1);
    rejects(truncated_name, "UEnum decoder accepted a truncated FName array");

    Bytes invalid_name_index;
    append_i32(invalid_name_index, 0);
    append_i32(invalid_name_index, 1);
    append_fname(invalid_name_index, 3, 0);
    rejects(invalid_name_index, "UEnum decoder accepted an invalid name-table index");

    Bytes negative_name_number;
    append_i32(negative_name_number, 0);
    append_i32(negative_name_number, 1);
    append_fname(negative_name_number, 1, -1);
    rejects(negative_name_number, "UEnum decoder accepted a negative FName number");

    Bytes trailing;
    append_i32(trailing, 0);
    append_i32(trailing, 0);
    trailing.push_back(0xAAu);
    rejects(trailing, "UEnum decoder silently accepted unknown native-tail bytes");

    auto wrong_dialect = summary;
    wrong_dialect.licensee_version = 2u;
    bool dialect_rejected = false;
    try {
        (void)outlast::ue3::decode_uenum_native_tail(tail, names, wrong_dialect);
    } catch (const outlast::ue3::PackageError&) {
        dialect_rejected = true;
    }
    require(dialect_rejected,
            "UEnum decoder accepted an unmeasured file/licensee dialect");

    auto legacy_version = summary;
    legacy_version.file_version = 755u;
    bool legacy_rejected = false;
    try {
        (void)outlast::ue3::decode_uenum_native_tail(tail, names, legacy_version);
    } catch (const outlast::ue3::PackageError&) {
        legacy_rejected = true;
    }
    require(legacy_rejected,
            "UEnum decoder accepted a pre-SuperField-move serialization version");

    auto invalid_name_table = names;
    invalid_name_table[1].index = 2u;
    bool name_table_rejected = false;
    try {
        (void)outlast::ue3::decode_uenum_native_tail(
            tail, invalid_name_table, summary);
    } catch (const outlast::ue3::PackageError&) {
        name_table_rejected = true;
    }
    require(name_table_rejected,
            "UEnum decoder accepted a non-aligned package name table");
}

void test_native_only_uenum_layout_probe_profiles_prefix_words() {
    using outlast::ue3::ExportEntry;
    using outlast::ue3::NameEntry;
    using outlast::ue3::PackageSummary;

    PackageSummary summary;
    summary.file_version = 868u;
    summary.licensee_version = 3u;
    summary.name_count = 3u;
    summary.import_count = 2u;
    summary.export_count = 2u;
    const std::vector<NameEntry> names{
        {0u, "None", 0u},
        {1u, "Ready", 0u},
        {2u, "State", 0u}
    };

    ExportEntry export_entry;
    export_entry.class_index = -1;
    export_entry.super_index = 2;
    export_entry.package_index = 0;
    export_entry.archetype = -2;

    Bytes payload;
    append_i32(payload, -1); // Import; deliberately matches ClassIndex.
    append_i32(payload, 2);  // Export; deliberately matches SuperIndex.
    append_i32(payload, 0);  // Null; deliberately matches PackageIndex.
    append_i32(payload, -2); // Import; deliberately matches Archetype.
    append_i32(payload, 1);  // Candidate Names.ArrayNum at byte offset 16.
    append_fname(payload, 1, 0);

    const auto probe = outlast::ue3::probe_native_only_uenum_layout(
        payload, names, summary, export_entry);
    require(std::find(probe.candidate_array_count_offsets.begin(),
                      probe.candidate_array_count_offsets.end(), 16u) !=
                probe.candidate_array_count_offsets.end(),
            "UEnum layout probe did not identify the validated 16-byte array-count candidate");
    require(probe.prefix16_candidate_count == 1u,
            "UEnum layout probe did not count the validated 16-byte prefix candidate");

    const auto& words = probe.prefix16_word_stats;
    require(words[0].word_index == 0u && words[0].import_count == 1u &&
            words[0].matches_class_index_count == 1u,
            "UEnum prefix word 0 package kind or ClassIndex comparison is incorrect");
    require(words[1].word_index == 1u && words[1].export_count == 1u &&
            words[1].matches_super_index_count == 1u,
            "UEnum prefix word 1 package kind or SuperIndex comparison is incorrect");
    require(words[2].word_index == 2u && words[2].null_count == 1u &&
            words[2].matches_package_index_count == 1u,
            "UEnum prefix word 2 package kind or PackageIndex comparison is incorrect");
    require(words[3].word_index == 3u && words[3].import_count == 1u &&
            words[3].matches_archetype_count == 1u,
            "UEnum prefix word 3 package kind or Archetype comparison is incorrect");

    auto bad_name = payload;
    bad_name[20] = 3u; // FName index is outside the complete name table.
    const auto rejected = outlast::ue3::probe_native_only_uenum_layout(
        bad_name, names, summary, export_entry);
    require(rejected.prefix16_candidate_count == 0u,
            "UEnum layout probe accepted a 16-byte prefix with an invalid FName index");

    auto wrong_dialect = summary;
    wrong_dialect.licensee_version = 2u;
    bool dialect_rejected = false;
    try {
        (void)outlast::ue3::probe_native_only_uenum_layout(
            payload, names, wrong_dialect, export_entry);
    } catch (const outlast::ue3::PackageError&) {
        dialect_rejected = true;
    }
    require(dialect_rejected,
            "UEnum layout probe accepted an unmeasured file/licensee dialect");
}

void test_byte_enum_symbolic_resolution() {
    using outlast::ue3::ByteEnumResolutionStatus;
    using outlast::ue3::EnumDeclaration;
    using outlast::ue3::PropertyByteEnumValue;

    const EnumDeclaration core_state{
        "Core", 12u, "State", 0,
        {{0u, 0, "Idle"}, {1u, 0, "Running"}, {2u, 1, "Paused"}}
    };
    const EnumDeclaration core_mode{
        "Core", 13u, "Mode", 0,
        {{0u, 0, "SinglePlayer"}, {1u, 0, "Cooperative"}}
    };

    const auto resolved = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"sTaTe", 0, 1u}, {core_state, core_mode});
    require(resolved.status == ByteEnumResolutionStatus::Resolved &&
            resolved.enum_package_id == "Core" &&
            resolved.enum_export_index == 12u &&
            resolved.value == 1u &&
            resolved.enumerator.resolved_name == "Running" &&
            resolved.enumerator.number == 0,
            "ByteProperty value did not resolve through its matching UEnum declaration");

    const auto suffix_resolved = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"State", 3, 2u},
        {EnumDeclaration{"Core", 14u, "State", 3,
                         {{0u, 0, "A"}, {1u, 0, "B"}, {2u, 4, "C"}}}});
    require(suffix_resolved.status == ByteEnumResolutionStatus::Resolved &&
            suffix_resolved.enumerator.resolved_name == "C" &&
            suffix_resolved.enumerator.number == 4,
            "ByteProperty/UEnum FName suffix matching was not preserved");

    const auto missing = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"MissingEnum", 0, 0u}, {core_state});
    require(missing.status == ByteEnumResolutionStatus::MissingDeclaration,
            "ByteProperty resolver did not report a missing enum declaration");

    const auto ambiguous = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"State", 0, 1u},
        {core_state,
         EnumDeclaration{"Engine", 3u, "State", 0,
                         {{0u, 0, "Off"}, {1u, 0, "On"}}}});
    require(ambiguous.status == ByteEnumResolutionStatus::AmbiguousDeclaration,
            "ByteProperty resolver guessed between two distinct UEnum declarations");

    const auto out_of_range = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"Mode", 0, 2u}, {core_mode});
    require(out_of_range.status == ByteEnumResolutionStatus::ValueOutOfRange,
            "ByteProperty resolver accepted a byte outside the UEnum Names array");

    const auto no_suffix_match = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"State", 1, 1u}, {core_state});
    require(no_suffix_match.status == ByteEnumResolutionStatus::MissingDeclaration,
            "ByteProperty resolver ignored the serialized enum FName number");

    const auto duplicate_copy = outlast::ue3::resolve_byte_enum_value(
        PropertyByteEnumValue{"State", 0, 1u}, {core_state, core_state});
    require(duplicate_copy.status == ByteEnumResolutionStatus::Resolved,
            "ByteProperty resolver did not deduplicate the same physical enum export");

    bool invalid_declaration_rejected = false;
    try {
        (void)outlast::ue3::resolve_byte_enum_value(
            PropertyByteEnumValue{"State", 0, 0u},
            {EnumDeclaration{"", 4u, "State", 0, {{0u, 0, "A"}}}});
    } catch (const outlast::ue3::PackageError&) {
        invalid_declaration_rejected = true;
    }
    require(invalid_declaration_rejected,
            "ByteProperty resolver accepted an enum declaration without a package identity");
}

void test_name_property_resolves_package_name_table_string() {
    const std::vector<std::string> names{
        "None", "Class", "Core", "StateName", "NameProperty", "Ready"};
    Bytes serial;
    append_fname(serial, 3); // StateName
    append_fname(serial, 4); // NameProperty
    append_i32(serial, 8);   // FName payload width
    append_i32(serial, 0);   // ArrayIndex
    append_fname(serial, 5, 2); // FName value -> Ready, with serialized number 2
    append_fname(serial, 0); // None terminator

    const auto fixture = build_zlib_export_fixture(
        -1, -1, 868u, 3u, names, std::move(serial));
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto name_table = reader.read_name_table();
    const auto exports = reader.read_export_table(name_table);
    const auto block = reader.read_tagged_properties(exports.front(), name_table);
    const auto decoded = std::get<outlast::ue3::PropertyNameValue>(
        block.properties.front().decoded_value);
    require(decoded.index == 5u && decoded.number == 2 &&
            decoded.resolved_name == "Ready",
            "NameProperty did not resolve its FName text while preserving the number");
    require(block.properties.front().value_bytes.size() == 8u,
            "NameProperty did not preserve its original eight-byte payload");
}

void test_class_property_decoding_and_graph_edge() {
    const std::vector<std::string> names{
        "None", "Class", "Core", "DefaultClass", "ClassProperty"};
    Bytes serial;
    append_fname(serial, 3); // DefaultClass
    append_fname(serial, 4); // ClassProperty
    append_i32(serial, 4);   // FPackageIndex
    append_i32(serial, 0);   // ArrayIndex
    append_i32(serial, -1);  // Import[0]
    append_fname(serial, 0); // None

    const auto fixture = build_zlib_export_fixture(
        -1, -1, 868u, 3u, names, std::move(serial));
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto name_table = reader.read_name_table();
    const auto exports = reader.read_export_table(name_table);
    const auto block = reader.read_tagged_properties(exports.front(), name_table);
    require(block.properties.size() == 1u &&
            std::holds_alternative<outlast::ue3::PropertyClassReference>(
                block.properties.front().decoded_value) &&
            std::get<outlast::ue3::PropertyClassReference>(
                block.properties.front().decoded_value).package_index == -1,
            "ClassProperty did not preserve its signed FPackageIndex target");

    const auto imports = reader.read_import_table(name_table);
    const auto dependencies = reader.read_dependency_table();
    auto graph = outlast::ue3::build_package_object_graph(
        reader.summary(), imports, exports, dependencies);
    const auto stats = outlast::ue3::append_tagged_property_reference_edges(
        graph, 0u, block, reader.summary().import_count, reader.summary().export_count);
    require(stats.total_reference_count == 0u &&
            stats.total_class_reference_count == 1u &&
            stats.non_null_class_reference_count == 1u &&
            stats.null_class_reference_count == 0u,
            "ClassProperty graph-reference counters are incorrect");
    require(graph.edges.size() == 3u &&
            graph.edges.back().relation ==
                outlast::ue3::PackageObjectRelation::TaggedClassPropertyReference &&
            graph.edges.back().target.kind == outlast::ue3::PackageObjectKind::Import &&
            graph.edges.back().target.index == 0u &&
            graph.edges.back().property_name == "DefaultClass",
            "ClassProperty did not create a separately labelled import graph edge");
}

void test_package_object_graph_and_signed_package_indices() {
    const auto fixture = build_zlib_export_fixture();
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto names = reader.read_name_table();
    const auto imports = reader.read_import_table(names);
    const auto exports = reader.read_export_table(names);
    const auto dependencies = reader.read_dependency_table();
    const auto graph = outlast::ue3::build_package_object_graph(
        reader.summary(), imports, exports, dependencies);

    require(graph.import_node_count == 1u, "object graph import node count is wrong");
    require(graph.export_node_count == 1u, "object graph export node count is wrong");
    require(graph.edges.size() == 2u, "object graph should contain class and DependsMap edges");
    require(graph.edges[0].source.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[0].source.index == 0u,
            "object graph class edge has the wrong source");
    require(graph.edges[0].relation == outlast::ue3::PackageObjectRelation::ExportClass,
            "object graph class edge has the wrong relation");
    require(graph.edges[0].target.kind == outlast::ue3::PackageObjectKind::Import &&
            graph.edges[0].target.index == 0u,
            "negative UE3 package index did not resolve to import zero");
    require(graph.edges[1].relation == outlast::ue3::PackageObjectRelation::DependsMap,
            "object graph dependency edge has the wrong relation");
    require(graph.edges[1].target.kind == outlast::ue3::PackageObjectKind::Import &&
            graph.edges[1].target.index == 0u,
            "DependsMap reference did not resolve to import zero");

    const auto null_ref = outlast::ue3::resolve_package_index(0, 1u, 1u);
    const auto export_ref = outlast::ue3::resolve_package_index(1, 1u, 1u);
    const auto import_ref = outlast::ue3::resolve_package_index(-1, 1u, 1u);
    require(null_ref.is_null(), "zero package index must resolve to null");
    require(export_ref.kind == outlast::ue3::PackageObjectKind::Export &&
            export_ref.index == 0u,
            "positive UE3 package index did not resolve to export zero");
    require(import_ref.kind == outlast::ue3::PackageObjectKind::Import &&
            import_ref.index == 0u,
            "negative UE3 package index did not resolve to import zero");
}

void test_package_object_graph_resolves_export_targets() {
    const auto fixture = build_zlib_export_fixture();
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto names = reader.read_name_table();
    const auto imports = reader.read_import_table(names);
    auto exports = reader.read_export_table(names);
    auto dependencies = reader.read_dependency_table();
    auto summary = reader.summary();

    summary.export_count = 2u;
    outlast::ue3::ExportEntry second_export;
    second_export.index = 1u;
    second_export.class_index = 1;      // Positive package index -> Export[0].
    second_export.super_index = -1;     // Negative package index -> Import[0].
    second_export.archetype = 1;        // Positive package index -> Export[0].
    exports.push_back(second_export);

    outlast::ue3::DependencyEntry second_dependency;
    second_dependency.export_index = 1u;
    second_dependency.package_indices.push_back(1);
    dependencies.entries.push_back(second_dependency);

    const auto graph = outlast::ue3::build_package_object_graph(
        summary, imports, exports, dependencies);
    require(graph.export_node_count == 2u, "multi-export graph node count is wrong");
    require(graph.edges.size() == 6u, "multi-export graph has an unexpected edge count");

    require(graph.edges[2].source.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[2].source.index == 1u,
            "second export class edge has the wrong source");
    require(graph.edges[2].relation == outlast::ue3::PackageObjectRelation::ExportClass &&
            graph.edges[2].target.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[2].target.index == 0u,
            "positive ClassIndex did not resolve to the first export");

    require(graph.edges[3].relation == outlast::ue3::PackageObjectRelation::ExportSuper &&
            graph.edges[3].target.kind == outlast::ue3::PackageObjectKind::Import &&
            graph.edges[3].target.index == 0u,
            "negative SuperIndex did not resolve to the first import");

    require(graph.edges[4].relation == outlast::ue3::PackageObjectRelation::ExportArchetype &&
            graph.edges[4].target.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[4].target.index == 0u,
            "positive Archetype did not resolve to the first export");

    require(graph.edges[5].relation == outlast::ue3::PackageObjectRelation::DependsMap &&
            graph.edges[5].target.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[5].target.index == 0u,
            "positive DependsMap reference did not resolve to the first export");
}

void test_tagged_property_object_references_extend_the_package_graph() {
    outlast::ue3::PackageObjectGraph graph;
    graph.import_node_count = 2u;
    graph.export_node_count = 2u;

    outlast::ue3::TaggedPropertyBlock block;
    outlast::ue3::TaggedProperty import_reference;
    import_reference.name = "Target";
    import_reference.array_index = 3;
    import_reference.decoded_value =
        outlast::ue3::PropertyObjectReference{-2};
    block.properties.push_back(import_reference);

    outlast::ue3::TaggedProperty export_reference;
    export_reference.name = "Owner";
    export_reference.array_index = 0;
    export_reference.decoded_value =
        outlast::ue3::PropertyObjectReference{2};
    block.properties.push_back(export_reference);

    outlast::ue3::TaggedProperty null_reference;
    null_reference.name = "OptionalTarget";
    null_reference.decoded_value =
        outlast::ue3::PropertyObjectReference{0};
    block.properties.push_back(null_reference);

    outlast::ue3::TaggedProperty class_reference;
    class_reference.name = "AllowedClass";
    class_reference.decoded_value =
        outlast::ue3::PropertyClassReference{-1};
    block.properties.push_back(class_reference);

    outlast::ue3::TaggedProperty null_class_reference;
    null_class_reference.name = "OptionalClass";
    null_class_reference.decoded_value =
        outlast::ue3::PropertyClassReference{0};
    block.properties.push_back(null_class_reference);

    outlast::ue3::TaggedProperty opaque_value;
    opaque_value.name = "OpaqueStruct";
    opaque_value.decoded_value = std::monostate{};
    block.properties.push_back(opaque_value);

    const auto stats = outlast::ue3::append_tagged_property_reference_edges(
        graph, 1u, block, 2u, 2u);
    require(stats.total_reference_count == 3u &&
            stats.non_null_reference_count == 2u &&
            stats.null_reference_count == 1u &&
            stats.total_class_reference_count == 2u &&
            stats.non_null_class_reference_count == 1u &&
            stats.null_class_reference_count == 1u,
            "tagged object/class reference accounting is incorrect");
    require(graph.edges.size() == 3u,
            "null or opaque properties incorrectly created object graph edges");

    require(graph.edges[0].source.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[0].source.index == 1u &&
            graph.edges[0].relation ==
                outlast::ue3::PackageObjectRelation::TaggedPropertyReference &&
            graph.edges[0].target.kind == outlast::ue3::PackageObjectKind::Import &&
            graph.edges[0].target.index == 1u &&
            graph.edges[0].property_name == "Target" &&
            graph.edges[0].property_array_index == 3,
            "negative ObjectProperty reference did not create its labelled import edge");

    require(graph.edges[1].target.kind == outlast::ue3::PackageObjectKind::Export &&
            graph.edges[1].target.index == 1u &&
            graph.edges[1].property_name == "Owner",
            "positive ObjectProperty reference did not create its export edge");
    require(graph.edges[2].relation ==
                outlast::ue3::PackageObjectRelation::TaggedClassPropertyReference &&
            graph.edges[2].target.kind == outlast::ue3::PackageObjectKind::Import &&
            graph.edges[2].target.index == 0u &&
            graph.edges[2].property_name == "AllowedClass",
            "ClassProperty reference did not create its typed class-reference edge");

    outlast::ue3::TaggedPropertyBlock malformed;
    outlast::ue3::TaggedProperty invalid_reference;
    invalid_reference.name = "Invalid";
    invalid_reference.decoded_value =
        outlast::ue3::PropertyObjectReference{-3};
    malformed.properties.push_back(invalid_reference);

    bool invalid_index_rejected = false;
    try {
        (void)outlast::ue3::append_tagged_property_reference_edges(
            graph, 1u, malformed, 2u, 2u);
    } catch (const outlast::ue3::PackageError&) {
        invalid_index_rejected = true;
    }
    require(invalid_index_rejected && graph.edges.size() == 3u,
            "invalid property reference was accepted or partially mutated the graph");

    outlast::ue3::TaggedPropertyBlock malformed_class;
    outlast::ue3::TaggedProperty invalid_class_reference;
    invalid_class_reference.name = "InvalidClass";
    invalid_class_reference.decoded_value =
        outlast::ue3::PropertyClassReference{-3};
    malformed_class.properties.push_back(invalid_class_reference);
    bool invalid_class_index_rejected = false;
    try {
        (void)outlast::ue3::append_tagged_property_reference_edges(
            graph, 1u, malformed_class, 2u, 2u);
    } catch (const outlast::ue3::PackageError&) {
        invalid_class_index_rejected = true;
    }
    require(invalid_class_index_rejected && graph.edges.size() == 3u,
            "invalid ClassProperty was accepted or partially mutated the graph");

    bool invalid_source_rejected = false;
    try {
        (void)outlast::ue3::append_tagged_property_reference_edges(
            graph, 2u, block, 2u, 2u);
    } catch (const outlast::ue3::PackageError&) {
        invalid_source_rejected = true;
    }
    require(invalid_source_rejected,
            "property-reference graph accepted an out-of-range source export");
}

outlast::ue3::PackageSnapshot make_catalog_package(
    const std::string& package_id,
    std::uint32_t import_count,
    std::vector<outlast::ue3::ImportEntry> imports,
    std::vector<outlast::ue3::ExportEntry> exports) {
    outlast::ue3::PackageSnapshot package;
    package.package_id = package_id;
    package.summary.name_count = 0u;
    package.summary.import_count = import_count;
    package.summary.export_count = static_cast<std::uint32_t>(exports.size());
    package.names = {};
    package.imports = std::move(imports);
    package.exports = std::move(exports);
    package.dependencies.entries.reserve(package.exports.size());
    for (std::uint32_t index = 0u; index < package.exports.size(); ++index) {
        package.dependencies.entries.push_back(
            outlast::ue3::DependencyEntry{index, {}});
    }
    return package;
}

void test_catalog_resolves_export_archetypes_across_package_owners() {
    using outlast::ue3::ExportArchetypeStatus;
    using outlast::ue3::ExportEntry;
    using outlast::ue3::ImportEntry;

    ExportEntry core_container;
    core_container.index = 0u;
    core_container.object_name = "Container";
    core_container.package_index = 0;
    ExportEntry core_template;
    core_template.index = 1u;
    core_template.object_name = "CoreTemplate";
    core_template.package_index = 0;
    auto core = make_catalog_package(
        "Core", 0u, {}, {core_container, core_template});

    ImportEntry extension_root;
    extension_root.index = 0u;
    extension_root.object_name = "Core";
    extension_root.package_index = 0;
    ImportEntry extension_container;
    extension_container.index = 1u;
    extension_container.object_name = "Container";
    extension_container.package_index = -1;
    ExportEntry extension_template;
    extension_template.index = 0u;
    extension_template.object_name = "NestedTemplate";
    extension_template.package_index = -2; // Outer is imported Core.Container.
    auto extension = make_catalog_package(
        "Extension", 2u, {extension_root, extension_container},
        {extension_template});

    ImportEntry game_root;
    game_root.index = 0u;
    game_root.object_name = "Core";
    game_root.package_index = 0;
    ImportEntry game_container;
    game_container.index = 1u;
    game_container.object_name = "Container";
    game_container.package_index = -1;
    ImportEntry game_nested_template;
    game_nested_template.index = 2u;
    game_nested_template.object_name = "NestedTemplate";
    game_nested_template.package_index = -2;
    ImportEntry missing_root;
    missing_root.index = 3u;
    missing_root.object_name = "MissingPackage";
    missing_root.package_index = 0;
    ImportEntry missing_object;
    missing_object.index = 4u;
    missing_object.object_name = "GhostTemplate";
    missing_object.package_index = -1; // Outer is the existing Core package root.

    ExportEntry local_template;
    local_template.index = 0u;
    local_template.object_name = "LocalTemplate";
    local_template.package_index = 0;
    ExportEntry local_instance;
    local_instance.index = 1u;
    local_instance.object_name = "LocalInstance";
    local_instance.archetype = 1; // LocalTemplate export zero.
    ExportEntry imported_instance;
    imported_instance.index = 2u;
    imported_instance.object_name = "ImportedInstance";
    imported_instance.archetype = -3; // NestedTemplate in Extension.
    ExportEntry missing_package_instance;
    missing_package_instance.index = 3u;
    missing_package_instance.object_name = "MissingPackageInstance";
    missing_package_instance.archetype = -4;
    ExportEntry missing_export_instance;
    missing_export_instance.index = 4u;
    missing_export_instance.object_name = "MissingExportInstance";
    missing_export_instance.archetype = -5;
    ExportEntry package_root_instance;
    package_root_instance.index = 5u;
    package_root_instance.object_name = "PackageRootInstance";
    package_root_instance.archetype = -1; // Import zero names only the Core package root.
    ExportEntry null_instance;
    null_instance.index = 6u;
    null_instance.object_name = "NullInstance";
    auto game = make_catalog_package(
        "Game", 5u,
        {game_root, game_container, game_nested_template, missing_root, missing_object},
        {local_template, local_instance, imported_instance, missing_package_instance,
         missing_export_instance, package_root_instance, null_instance});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(extension));
    catalog.add_package(std::move(game));

    const auto resolutions = catalog.resolve_export_archetypes("Game");
    require(resolutions.size() == 7u,
            "Archetype resolver returned the wrong export count");

    require(resolutions[0].status == ExportArchetypeStatus::NullReference &&
            resolutions[0].target_export_index == -1,
            "null Archetype reference did not retain a distinct status");
    require(resolutions[1].status == ExportArchetypeStatus::ResolvedExport &&
            resolutions[1].root_package_id == "Game" &&
            resolutions[1].target_package_id == "Game" &&
            resolutions[1].target_export_index == 0,
            "local Archetype reference did not resolve to the source export");
    require(resolutions[2].status == ExportArchetypeStatus::ResolvedExport &&
            resolutions[2].root_package_id == "Core" &&
            resolutions[2].target_package_id == "Extension" &&
            resolutions[2].target_export_index == 0,
            "imported Archetype did not resolve to its physical owner package");
    require(resolutions[3].status == ExportArchetypeStatus::MissingPackage &&
            resolutions[3].target_package_id == "MissingPackage" &&
            resolutions[3].target_export_index == -1,
            "Archetype reference with a missing package lost its status");
    require(resolutions[4].status == ExportArchetypeStatus::MissingExport &&
            resolutions[4].root_package_id == "Core" &&
            resolutions[4].target_export_index == -1,
            "Archetype reference with a missing export lost its status");
    require(resolutions[5].status == ExportArchetypeStatus::MissingExport,
            "package-root import was incorrectly treated as an Archetype object");
    require(resolutions[6].status == ExportArchetypeStatus::NullReference,
            "zero Archetype reference was not preserved as null");
}

void test_catalog_resolves_archetype_template_chains_and_cycles() {
    using outlast::ue3::ArchetypeChainStatus;
    using outlast::ue3::ExportEntry;
    using outlast::ue3::ImportEntry;

    ExportEntry base;
    base.index = 0u;
    base.object_name = "BaseTemplate";
    base.package_index = 0;
    ExportEntry middle;
    middle.index = 1u;
    middle.object_name = "MiddleTemplate";
    middle.package_index = 0;
    middle.archetype = 1;
    ExportEntry leaf;
    leaf.index = 2u;
    leaf.object_name = "LeafTemplate";
    leaf.package_index = 0;
    leaf.archetype = 2;
    ExportEntry cycle_a;
    cycle_a.index = 3u;
    cycle_a.object_name = "CycleA";
    cycle_a.package_index = 0;
    cycle_a.archetype = 5;
    ExportEntry cycle_b;
    cycle_b.index = 4u;
    cycle_b.object_name = "CycleB";
    cycle_b.package_index = 0;
    cycle_b.archetype = 4;
    ExportEntry no_template;
    no_template.index = 5u;
    no_template.object_name = "NoTemplate";
    no_template.package_index = 0;
    ExportEntry instance;
    instance.index = 6u;
    instance.object_name = "Instance";
    instance.package_index = 0;
    instance.archetype = 4;
    ExportEntry imported_instance;
    imported_instance.index = 7u;
    imported_instance.object_name = "ImportedInstance";
    imported_instance.package_index = 0;
    imported_instance.archetype = -2;

    ImportEntry external_root;
    external_root.index = 0u;
    external_root.object_name = "ExternalBase";
    external_root.package_index = 0;
    ImportEntry external_template;
    external_template.index = 1u;
    external_template.object_name = "ExternalTemplate";
    external_template.package_index = -1;
    auto package = make_catalog_package(
        "Templates", 2u, {external_root, external_template},
        {base, middle, leaf, cycle_a, cycle_b, no_template, instance, imported_instance});

    ExportEntry external_base;
    external_base.index = 0u;
    external_base.object_name = "ExternalBase";
    external_base.package_index = 0;
    ExportEntry external_parent;
    external_parent.index = 1u;
    external_parent.object_name = "ExternalTemplate";
    external_parent.package_index = 0;
    external_parent.archetype = 1;
    auto external_package = make_catalog_package(
        "ExternalBase", 0u, {}, {external_base, external_parent});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(package));
    catalog.add_package(std::move(external_package));
    const auto chains = catalog.resolve_export_archetype_chains("Templates");
    require(chains.size() == 8u, "archetype chain resolver returned wrong export count");
    require(chains[0].status == ArchetypeChainStatus::NullReference &&
            chains[0].chain.empty(),
            "null source archetype did not remain a distinct empty chain");
    require(chains[1].status == ArchetypeChainStatus::Complete &&
            chains[1].chain.size() == 1u &&
            chains[1].chain[0].object_name == "BaseTemplate",
            "one-hop archetype chain did not terminate at null");
    require(chains[2].status == ArchetypeChainStatus::Complete &&
            chains[2].chain.size() == 2u &&
            chains[2].chain[0].object_name == "MiddleTemplate" &&
            chains[2].chain[1].object_name == "BaseTemplate",
            "two-hop archetype chain order or termination is incorrect");
    require(chains[6].status == ArchetypeChainStatus::Cycle &&
            chains[6].chain.size() == 2u,
            "archetype cycle was not detected with bounded traversal");
    require(chains[7].status == ArchetypeChainStatus::Complete &&
            chains[7].chain.size() == 2u &&
            chains[7].chain[0].package_id == "ExternalBase" &&
            chains[7].chain[0].object_name == "ExternalTemplate" &&
            chains[7].chain[1].object_name == "ExternalBase",
            "cross-package Archetype chain did not follow its imported owner and parent");
}

void test_catalog_resolves_cross_package_class_hierarchies() {
    using outlast::ue3::ClassHierarchyStatus;
    using outlast::ue3::ExportEntry;
    using outlast::ue3::ImportEntry;

    ExportEntry object_class;
    object_class.index = 0u;
    object_class.object_name = "Object";
    object_class.package_index = 0;

    ExportEntry actor_class;
    actor_class.index = 1u;
    actor_class.object_name = "Actor";
    actor_class.super_index = 1; // Object export 0.

    ExportEntry pawn_class;
    pawn_class.index = 2u;
    pawn_class.object_name = "Pawn";
    pawn_class.super_index = 2; // Actor export 1.

    ExportEntry player_pawn_class;
    player_pawn_class.index = 3u;
    player_pawn_class.object_name = "PlayerPawn";
    player_pawn_class.super_index = 3; // Pawn export 2.

    ExportEntry cycle_a;
    cycle_a.index = 4u;
    cycle_a.object_name = "CycleA";
    cycle_a.super_index = 6; // CycleB export 5.

    ExportEntry cycle_b;
    cycle_b.index = 5u;
    cycle_b.object_name = "CycleB";
    cycle_b.super_index = 5; // CycleA export 4.

    auto core = make_catalog_package(
        "Core", 0u, {},
        {object_class, actor_class, pawn_class, player_pawn_class, cycle_a, cycle_b});

    ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    ImportEntry player_pawn_import;
    player_pawn_import.index = 1u;
    player_pawn_import.object_name = "PlayerPawn";
    player_pawn_import.package_index = -1; // Outer is the Core package root.

    ImportEntry cycle_import;
    cycle_import.index = 2u;
    cycle_import.object_name = "CycleA";
    cycle_import.package_index = -1;

    ImportEntry missing_root;
    missing_root.index = 3u;
    missing_root.object_name = "MissingCore";
    missing_root.package_index = 0;

    ImportEntry missing_class;
    missing_class.index = 4u;
    missing_class.object_name = "GhostClass";
    missing_class.package_index = -4;

    ExportEntry player_character;
    player_character.index = 0u;
    player_character.object_name = "PlayerCharacter";
    player_character.class_index = -2; // Imported PlayerPawn.

    ExportEntry cycle_owner;
    cycle_owner.index = 1u;
    cycle_owner.object_name = "CycleOwner";
    cycle_owner.class_index = -3; // Imported CycleA.

    ExportEntry missing_owner;
    missing_owner.index = 2u;
    missing_owner.object_name = "MissingOwner";
    missing_owner.class_index = -5; // Import under missing package.

    ExportEntry null_class_owner;
    null_class_owner.index = 3u;
    null_class_owner.object_name = "NullClassOwner";

    ExportEntry local_base;
    local_base.index = 4u;
    local_base.object_name = "LocalBase";

    ExportEntry local_derived;
    local_derived.index = 5u;
    local_derived.object_name = "LocalDerived";
    local_derived.super_index = 5; // LocalBase export 4.

    ExportEntry local_owner;
    local_owner.index = 6u;
    local_owner.object_name = "LocalOwner";
    local_owner.class_index = 6; // LocalDerived export 5.

    auto game = make_catalog_package(
        "Game", 5u,
        {root, player_pawn_import, cycle_import, missing_root, missing_class},
        {player_character, cycle_owner, missing_owner, null_class_owner,
         local_base, local_derived, local_owner});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(game));

    const auto hierarchies = catalog.resolve_export_class_hierarchies("Game");
    require(hierarchies.size() == 7u,
            "class hierarchy resolver returned the wrong export count");

    require(hierarchies[0].status == ClassHierarchyStatus::Complete &&
            hierarchies[0].classes.size() == 4u &&
            hierarchies[0].classes[0].object_name == "PlayerPawn" &&
            hierarchies[0].classes[1].object_name == "Pawn" &&
            hierarchies[0].classes[2].object_name == "Actor" &&
            hierarchies[0].classes[3].object_name == "Object",
            "cross-package imported class inheritance chain was not resolved");

    require(hierarchies[1].status == ClassHierarchyStatus::InheritanceCycle &&
            hierarchies[1].classes.size() == 2u &&
            hierarchies[1].classes[0].object_name == "CycleA" &&
            hierarchies[1].classes[1].object_name == "CycleB",
            "class inheritance cycle was not detected");

    require(hierarchies[2].status == ClassHierarchyStatus::MissingPackage &&
            hierarchies[2].classes.empty(),
            "class reference under a missing package was not reported");

    require(hierarchies[3].status == ClassHierarchyStatus::NullClassReference &&
            hierarchies[3].classes.empty(),
            "null ClassIndex was not preserved as a distinct status");

    require(hierarchies[6].status == ClassHierarchyStatus::Complete &&
            hierarchies[6].classes.size() == 2u &&
            hierarchies[6].classes[0].object_name == "LocalDerived" &&
            hierarchies[6].classes[1].object_name == "LocalBase" &&
            hierarchies[6].classes[0].package_id == "Game",
            "local export class inheritance chain was not resolved");
}

void test_reflection_export_kind_classification() {
    using outlast::ue3::ClassHierarchyStatus;
    using outlast::ue3::ExportClassHierarchy;
    using outlast::ue3::ClassHierarchyEntry;
    using outlast::ue3::ReflectionObjectKind;

    std::vector<ExportClassHierarchy> hierarchies;
    const auto add = [&hierarchies](
        ClassHierarchyStatus status,
        const std::vector<std::string>& class_names) {
        ExportClassHierarchy hierarchy;
        hierarchy.source_export_index =
            static_cast<std::uint32_t>(hierarchies.size());
        hierarchy.status = status;
        for (const auto& class_name : class_names) {
            hierarchy.classes.push_back(ClassHierarchyEntry{
                "Core", static_cast<std::uint32_t>(hierarchy.classes.size()), class_name});
        }
        hierarchies.push_back(std::move(hierarchy));
    };

    add(ClassHierarchyStatus::Complete, {"Class", "Struct", "Object"});
    add(ClassHierarchyStatus::Complete, {"Enum", "Field", "Object"});
    add(ClassHierarchyStatus::Complete, {"ScriptStruct", "Struct", "Object"});
    add(ClassHierarchyStatus::Complete, {"Function", "Struct", "Object"});
    add(ClassHierarchyStatus::Complete, {"Struct", "Object"});
    add(ClassHierarchyStatus::Complete, {"ByteProperty", "Property", "Field"});
    add(ClassHierarchyStatus::Complete, {"Object"});
    add(ClassHierarchyStatus::InheritanceCycle, {"Enum", "Field"});
    add(ClassHierarchyStatus::Complete, {"eNuM", "Field"});

    const auto kinds = outlast::ue3::classify_export_reflection_kinds(hierarchies);
    require(kinds.size() == hierarchies.size(),
            "reflection-kind classifier returned the wrong export count");
    const std::vector<ReflectionObjectKind> expected{
        ReflectionObjectKind::Class,
        ReflectionObjectKind::Enum,
        ReflectionObjectKind::ScriptStruct,
        ReflectionObjectKind::Function,
        ReflectionObjectKind::Struct,
        ReflectionObjectKind::Property,
        ReflectionObjectKind::OtherResolved,
        ReflectionObjectKind::Unresolved,
        ReflectionObjectKind::Enum
    };
    for (std::size_t index = 0u; index < expected.size(); ++index) {
        require(kinds[index].source_export_index == index &&
                kinds[index].kind == expected[index],
                "reflection object kind was not classified from its resolved class chain");
    }

    auto misaligned = hierarchies;
    misaligned[0].source_export_index = 1u;
    bool misalignment_rejected = false;
    try {
        (void)outlast::ue3::classify_export_reflection_kinds(misaligned);
    } catch (const outlast::ue3::PackageError&) {
        misalignment_rejected = true;
    }
    require(misalignment_rejected,
            "reflection-kind classifier accepted misaligned source export indices");

    std::vector<ExportClassHierarchy> empty_complete(1u);
    empty_complete.front().source_export_index = 0u;
    empty_complete.front().status = ClassHierarchyStatus::Complete;
    bool empty_chain_rejected = false;
    try {
        (void)outlast::ue3::classify_export_reflection_kinds(empty_complete);
    } catch (const outlast::ue3::PackageError&) {
        empty_chain_rejected = true;
    }
    require(empty_chain_rejected,
            "reflection-kind classifier accepted a complete empty class chain");
}

void test_package_catalog_rejects_invalid_class_and_super_references() {
    auto invalid_class = make_catalog_package("InvalidClass", 0u, {}, {outlast::ue3::ExportEntry{}});
    invalid_class.exports[0].index = 0u;
    invalid_class.exports[0].class_index = 2; // One-based export 2 does not exist.

    outlast::ue3::PackageCatalog catalog;
    bool class_rejected = false;
    try {
        catalog.add_package(std::move(invalid_class));
    } catch (const outlast::ue3::PackageError&) {
        class_rejected = true;
    }
    require(class_rejected,
            "package catalog accepted an export ClassIndex outside its package tables");

    auto invalid_super = make_catalog_package("InvalidSuper", 0u, {}, {outlast::ue3::ExportEntry{}});
    invalid_super.exports[0].index = 0u;
    invalid_super.exports[0].super_index = -1; // Import table is empty.
    bool super_rejected = false;
    try {
        catalog.add_package(std::move(invalid_super));
    } catch (const outlast::ue3::PackageError&) {
        super_rejected = true;
    }
    require(super_rejected,
            "package catalog accepted an export SuperIndex outside its package tables");

    auto invalid_archetype = make_catalog_package(
        "InvalidArchetype", 0u, {}, {outlast::ue3::ExportEntry{}});
    invalid_archetype.exports[0].index = 0u;
    invalid_archetype.exports[0].archetype = 2; // One-based export 2 is not present.
    bool archetype_rejected = false;
    try {
        catalog.add_package(std::move(invalid_archetype));
    } catch (const outlast::ue3::PackageError&) {
        archetype_rejected = true;
    }
    require(archetype_rejected,
            "package catalog accepted an export Archetype outside its package tables");
}

void test_catalog_resolves_tagged_property_references_to_package_exports() {
    outlast::ue3::ExportEntry target_container;
    target_container.index = 0u;
    target_container.object_name = "Controller";
    target_container.package_index = 0;

    outlast::ue3::ExportEntry target_object;
    target_object.index = 1u;
    target_object.object_name = "NestedObject";
    target_object.package_index = 1;

    auto core = make_catalog_package(
        "Core", 0u, {}, {target_container, target_object});

    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    outlast::ue3::ImportEntry controller;
    controller.index = 1u;
    controller.object_name = "Controller";
    controller.package_index = -1;

    outlast::ue3::ImportEntry nested_object;
    nested_object.index = 2u;
    nested_object.object_name = "NestedObject";
    nested_object.package_index = -2;

    outlast::ue3::ImportEntry missing_root;
    missing_root.index = 3u;
    missing_root.object_name = "MissingPackage";
    missing_root.package_index = 0;

    outlast::ue3::ImportEntry missing_object;
    missing_object.index = 4u;
    missing_object.object_name = "Ghost";
    missing_object.package_index = -4;

    outlast::ue3::ExportEntry local_object;
    local_object.index = 0u;
    local_object.object_name = "Pawn";
    local_object.package_index = 0;

    auto game = make_catalog_package(
        "Game", 5u,
        {root, controller, nested_object, missing_root, missing_object},
        {local_object});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(game));

    outlast::ue3::PackageObjectGraph graph;
    graph.import_node_count = 5u;
    graph.export_node_count = 1u;

    graph.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::TaggedPropertyReference,
        {outlast::ue3::PackageObjectKind::Import, 2u},
        "ActiveObject",
        1
    });
    graph.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::TaggedPropertyReference,
        {outlast::ue3::PackageObjectKind::Export, 0u},
        "Self",
        0
    });
    graph.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::TaggedPropertyReference,
        {outlast::ue3::PackageObjectKind::Import, 4u},
        "MissingReference",
        0
    });
    graph.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::TaggedClassPropertyReference,
        {outlast::ue3::PackageObjectKind::Import, 1u},
        "RequiredClass",
        2
    });
    // Non-property table edges are not returned by the property resolver.
    graph.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::ExportClass,
        {outlast::ue3::PackageObjectKind::Import, 0u},
        {},
        0
    });

    const auto resolved =
        catalog.resolve_tagged_property_references("Game", graph);
    require(resolved.size() == 4u,
            "tagged-property resolver included a non-property edge or lost a property edge");

    require(resolved[0].source_export_index == 0u &&
            resolved[0].property_name == "ActiveObject" &&
            resolved[0].property_array_index == 1 &&
            resolved[0].target_kind == outlast::ue3::PackageObjectKind::Import &&
            resolved[0].status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
            resolved[0].target_package_id == "Core" &&
            resolved[0].target_export_index == 1,
            "nested cross-package ObjectProperty reference did not resolve to its concrete export");

    require(resolved[1].property_name == "Self" &&
            resolved[1].target_kind == outlast::ue3::PackageObjectKind::Export &&
            resolved[1].status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
            resolved[1].target_package_id == "Game" &&
            resolved[1].target_export_index == 0,
            "local ObjectProperty reference did not resolve inside its source package");

    require(resolved[2].property_name == "MissingReference" &&
            resolved[2].status == outlast::ue3::ImportResolutionStatus::MissingPackage &&
            resolved[2].target_package_id == "MissingPackage" &&
            resolved[2].target_export_index == -1,
            "unresolved external ObjectProperty target lost its explicit missing-package status");
    require(resolved[3].relation ==
                outlast::ue3::PackageObjectRelation::TaggedClassPropertyReference &&
            resolved[3].property_name == "RequiredClass" &&
            resolved[3].target_kind == outlast::ue3::PackageObjectKind::Import &&
            resolved[3].status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
            resolved[3].target_package_id == "Core" &&
            resolved[3].target_export_index == 0,
            "cross-package ClassProperty reference did not resolve through the registered catalog");
}

void test_catalog_rejects_malformed_tagged_property_graph_edges() {
    auto source = make_catalog_package("Source", 0u, {}, {});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(source));

    outlast::ue3::PackageObjectGraph wrong_dimensions;
    wrong_dimensions.import_node_count = 0u;
    wrong_dimensions.export_node_count = 1u;
    bool dimensions_rejected = false;
    try {
        (void)catalog.resolve_tagged_property_references("Source", wrong_dimensions);
    } catch (const outlast::ue3::PackageError&) {
        dimensions_rejected = true;
    }
    require(dimensions_rejected,
            "catalog accepted an object graph with mismatched package dimensions");

    outlast::ue3::PackageObjectGraph invalid_edge;
    invalid_edge.import_node_count = 0u;
    invalid_edge.export_node_count = 0u;
    invalid_edge.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::TaggedPropertyReference,
        {outlast::ue3::PackageObjectKind::Import, 0u},
        "InvalidSource",
        0
    });

    bool source_rejected = false;
    try {
        (void)catalog.resolve_tagged_property_references("Source", invalid_edge);
    } catch (const outlast::ue3::PackageError&) {
        source_rejected = true;
    }
    require(source_rejected,
            "catalog accepted a tagged property edge with an invalid source export");
}

void test_cross_package_import_resolution_by_outer_path() {
    outlast::ue3::ExportEntry object_a;
    object_a.index = 0u;
    object_a.object_name = "ObjectA";
    object_a.package_index = 0;

    outlast::ue3::ExportEntry nested;
    nested.index = 1u;
    nested.object_name = "Nested";
    nested.package_index = 1;

    auto core = make_catalog_package("Core", 0u, {}, {object_a, nested});

    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.class_package = "Core";
    root.class_name = "Package";
    root.package_index = 0;

    outlast::ue3::ImportEntry object_import;
    object_import.index = 1u;
    object_import.object_name = "ObjectA";
    object_import.class_package = "Core";
    object_import.class_name = "Object";
    object_import.package_index = -1;

    outlast::ue3::ImportEntry nested_import;
    nested_import.index = 2u;
    nested_import.object_name = "Nested";
    nested_import.class_package = "Core";
    nested_import.class_name = "Object";
    nested_import.package_index = -2;

    outlast::ue3::ImportEntry missing_import;
    missing_import.index = 3u;
    missing_import.object_name = "NotInCore";
    missing_import.class_package = "Core";
    missing_import.class_name = "Object";
    missing_import.package_index = -1;

    auto game = make_catalog_package(
        "Game", 4u, {root, object_import, nested_import, missing_import}, {});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(game));

    const auto resolutions = catalog.resolve_imports("game");
    require(catalog.size() == 2u, "package catalog size is wrong");
    require(resolutions.size() == 4u, "cross-package resolver returned the wrong import count");
    require(resolutions[0].status == outlast::ue3::ImportResolutionStatus::PackageRoot &&
            resolutions[0].target_package_id == "Core",
            "root package import did not resolve to the registered package");
    require(resolutions[1].status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
            resolutions[1].target_export_index == 0,
            "direct imported object did not resolve to its target export");
    require(resolutions[2].status == outlast::ue3::ImportResolutionStatus::ResolvedExport &&
            resolutions[2].target_export_index == 1 &&
            resolutions[2].object_path.size() == 2u &&
            resolutions[2].object_path[0].name == "ObjectA" &&
            resolutions[2].object_path[1].name == "Nested",
            "nested imported object did not resolve through its complete outer path");
    require(resolutions[3].status == outlast::ue3::ImportResolutionStatus::MissingExport,
            "missing target object was not reported as MissingExport");
}

void test_cross_package_import_resolution_follows_local_export_outers() {
    outlast::ue3::ExportEntry target_container;
    target_container.index = 0u;
    target_container.object_name = "Container";
    target_container.package_index = 0;

    outlast::ue3::ExportEntry target_inner;
    target_inner.index = 1u;
    target_inner.object_name = "Inner";
    target_inner.package_index = 1;

    outlast::ue3::ExportEntry target_leaf;
    target_leaf.index = 2u;
    target_leaf.object_name = "Leaf";
    target_leaf.package_index = 2;

    auto target = make_catalog_package(
        "Core", 0u, {}, {target_container, target_inner, target_leaf});

    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    outlast::ue3::ImportEntry leaf_import;
    leaf_import.index = 1u;
    leaf_import.object_name = "Leaf";
    leaf_import.package_index = 2; // The outer is source export 1.

    outlast::ue3::ExportEntry source_container;
    source_container.index = 0u;
    source_container.object_name = "Container";
    source_container.package_index = -1; // Its outer is imported package Core.

    outlast::ue3::ExportEntry source_inner;
    source_inner.index = 1u;
    source_inner.object_name = "Inner";
    source_inner.package_index = 1; // Its outer is source export 0.

    auto source = make_catalog_package(
        "Game", 2u, {root, leaf_import}, {source_container, source_inner});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(target));
    catalog.add_package(std::move(source));

    const auto resolutions = catalog.resolve_imports("Game");
    require(resolutions.size() == 2u, "mixed-outer resolver returned the wrong import count");
    require(resolutions[0].status ==
                outlast::ue3::ImportResolutionStatus::PackageRoot,
            "mixed-outer fixture package root did not resolve");
    require(resolutions[1].status ==
                outlast::ue3::ImportResolutionStatus::ResolvedExport &&
            resolutions[1].target_package_id == "Core" &&
            resolutions[1].target_export_index == 2,
            "import nested below a local export did not resolve in the external package");
    require(resolutions[1].object_path.size() == 3u &&
            resolutions[1].object_path[0].name == "Container" &&
            resolutions[1].object_path[1].name == "Inner" &&
            resolutions[1].object_path[2].name == "Leaf",
            "mixed import/export outer chain produced an incorrect object path");
}

void test_cross_package_import_resolution_rejects_mixed_outer_cycles() {
    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    outlast::ue3::ImportEntry cyclic_import;
    cyclic_import.index = 1u;
    cyclic_import.object_name = "Nested";
    cyclic_import.package_index = 1; // Outer is the export below.

    outlast::ue3::ExportEntry cyclic_export;
    cyclic_export.index = 0u;
    cyclic_export.object_name = "LocalOuter";
    cyclic_export.package_index = -2; // Outer points back to the import above.

    auto source = make_catalog_package(
        "Source", 2u, {root, cyclic_import}, {cyclic_export});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(source));

    const auto resolutions = catalog.resolve_imports("Source");
    require(resolutions[1].status ==
                outlast::ue3::ImportResolutionStatus::InvalidOuterChain,
            "mixed import/export outer cycle was not rejected");
}

void test_package_catalog_rejects_invalid_export_outer_reference() {
    outlast::ue3::ExportEntry invalid;
    invalid.index = 0u;
    invalid.object_name = "InvalidOuter";
    invalid.package_index = 2; // No second export exists.

    auto source = make_catalog_package("Source", 0u, {}, {invalid});
    outlast::ue3::PackageCatalog catalog;
    bool rejected = false;
    try {
        catalog.add_package(std::move(source));
    } catch (const outlast::ue3::PackageError&) {
        rejected = true;
    }
    require(rejected, "package catalog accepted an out-of-range export outer reference");
}

void test_cross_package_import_resolution_reports_ambiguous_exports() {
    outlast::ue3::ExportEntry first;
    first.index = 0u;
    first.object_name = "Duplicate";
    first.package_index = 0;

    outlast::ue3::ExportEntry second;
    second.index = 1u;
    second.object_name = "Duplicate";
    second.package_index = 0;

    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    outlast::ue3::ImportEntry child;
    child.index = 1u;
    child.object_name = "Duplicate";
    child.package_index = -1;

    auto core = make_catalog_package("Core", 0u, {}, {first, second});
    auto source = make_catalog_package("Game", 2u, {root, child}, {});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(source));

    const auto resolutions = catalog.resolve_imports("Game");
    require(resolutions[1].status ==
                outlast::ue3::ImportResolutionStatus::AmbiguousExport,
            "duplicate export path was not reported as ambiguous");
}

void test_cross_package_import_resolution_reports_missing_and_unsupported_paths() {
    outlast::ue3::ImportEntry missing_root;
    missing_root.index = 0u;
    missing_root.object_name = "UnknownPackage";
    missing_root.package_index = 0;

    outlast::ue3::ImportEntry missing_child;
    missing_child.index = 1u;
    missing_child.object_name = "Object";
    missing_child.package_index = -1;

    outlast::ue3::ExportEntry local_outer;
    local_outer.index = 0u;
    local_outer.object_name = "LocalOuter";
    local_outer.package_index = 0;

    outlast::ue3::ImportEntry positive_outer;
    positive_outer.index = 2u;
    positive_outer.object_name = "NestedExternal";
    positive_outer.package_index = 1;

    auto source = make_catalog_package(
        "Source", 3u, {missing_root, missing_child, positive_outer}, {local_outer});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(source));

    const auto resolutions = catalog.resolve_imports("Source");
    require(resolutions[0].status == outlast::ue3::ImportResolutionStatus::MissingPackage,
            "missing package root was not reported");
    require(resolutions[1].status == outlast::ue3::ImportResolutionStatus::MissingPackage,
            "child import with missing package root was not reported");
    require(resolutions[2].status ==
                outlast::ue3::ImportResolutionStatus::UnsupportedOuterReference,
            "positive import outer reference was not marked as unsupported");
}

void test_cross_package_import_resolution_resolves_exports_nested_under_imported_outers() {
    using outlast::ue3::ImportResolutionStatus;

    outlast::ue3::ExportEntry container;
    container.index = 0u;
    container.object_name = "Container";
    container.package_index = 0;

    outlast::ue3::ExportEntry nested_under_import;
    nested_under_import.index = 0u;
    nested_under_import.object_name = "NestedObject";
    nested_under_import.package_index = -2; // Outer is import 1 (Core.Container).

    outlast::ue3::ImportEntry core_root;
    core_root.index = 0u;
    core_root.object_name = "Core";
    core_root.package_index = 0;

    auto core = make_catalog_package("Core", 0u, {}, {container});
    outlast::ue3::ImportEntry extension_container;
    extension_container.index = 1u;
    extension_container.object_name = "Container";
    extension_container.package_index = -1; // Outer is the imported Core root.
    auto extension = make_catalog_package(
        "Extension", 2u, {core_root, extension_container}, {nested_under_import});

    outlast::ue3::ImportEntry source_container;
    source_container.index = 1u;
    source_container.object_name = "Container";
    source_container.package_index = -1;
    outlast::ue3::ImportEntry source_nested;
    source_nested.index = 2u;
    source_nested.object_name = "NestedObject";
    source_nested.package_index = -2;
    auto source = make_catalog_package(
        "Game", 3u, {core_root, source_container, source_nested}, {});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(extension));
    catalog.add_package(std::move(source));

    const auto extension_imports = catalog.resolve_imports("Extension");
    require(extension_imports.size() == 2u &&
            extension_imports[1].status == ImportResolutionStatus::ResolvedExport &&
            extension_imports[1].root_package_id == "Core" &&
            extension_imports[1].target_package_id == "Core" &&
            extension_imports[1].target_export_index == 0,
            "intermediate package did not resolve its imported outer object");

    const auto resolutions = catalog.resolve_imports("Game");
    require(resolutions.size() == 3u &&
            resolutions[2].status == ImportResolutionStatus::ResolvedExport &&
            resolutions[2].root_package_id == "Core" &&
            resolutions[2].target_package_id == "Extension" &&
            resolutions[2].target_export_index == 0 &&
            resolutions[2].object_path.size() == 2u &&
            resolutions[2].object_path[0].name == "Container" &&
            resolutions[2].object_path[1].name == "NestedObject",
            "export nested under a cross-package imported outer did not resolve to its owner");
}

void test_cross_package_import_resolution_follows_multiple_imported_outers() {
    using outlast::ue3::ImportResolutionStatus;

    outlast::ue3::ExportEntry container;
    container.index = 0u;
    container.object_name = "Container";
    container.package_index = 0;
    auto core = make_catalog_package("Core", 0u, {}, {container});

    outlast::ue3::ImportEntry middle_root;
    middle_root.index = 0u;
    middle_root.object_name = "Core";
    middle_root.package_index = 0;
    outlast::ue3::ImportEntry middle_container;
    middle_container.index = 1u;
    middle_container.object_name = "Container";
    middle_container.package_index = -1;
    outlast::ue3::ExportEntry inner;
    inner.index = 0u;
    inner.object_name = "Inner";
    inner.package_index = -2;
    auto middle = make_catalog_package(
        "Middle", 2u, {middle_root, middle_container}, {inner});

    outlast::ue3::ImportEntry leaf_root;
    leaf_root.index = 0u;
    leaf_root.object_name = "Core";
    leaf_root.package_index = 0;
    outlast::ue3::ImportEntry leaf_container;
    leaf_container.index = 1u;
    leaf_container.object_name = "Container";
    leaf_container.package_index = -1;
    outlast::ue3::ImportEntry leaf_inner;
    leaf_inner.index = 2u;
    leaf_inner.object_name = "Inner";
    leaf_inner.package_index = -2;
    outlast::ue3::ExportEntry leaf_base_class;
    leaf_base_class.index = 0u;
    leaf_base_class.object_name = "BaseClass";
    leaf_base_class.package_index = 0;
    outlast::ue3::ExportEntry leaf_class;
    leaf_class.index = 1u;
    leaf_class.object_name = "LeafClass";
    leaf_class.package_index = -3;
    leaf_class.super_index = 1; // BaseClass is local export zero.
    outlast::ue3::ExportEntry leaf_class_child;
    leaf_class_child.index = 2u;
    leaf_class_child.object_name = "LeafClassChild";
    leaf_class_child.package_index = 2; // Local outer is LeafClass export one.
    auto leaf = make_catalog_package(
        "Leaf", 3u, {leaf_root, leaf_container, leaf_inner},
        {leaf_base_class, leaf_class, leaf_class_child});

    outlast::ue3::ImportEntry game_root;
    game_root.index = 0u;
    game_root.object_name = "Core";
    game_root.package_index = 0;
    outlast::ue3::ImportEntry game_container;
    game_container.index = 1u;
    game_container.object_name = "Container";
    game_container.package_index = -1;
    outlast::ue3::ImportEntry game_inner;
    game_inner.index = 2u;
    game_inner.object_name = "Inner";
    game_inner.package_index = -2;
    outlast::ue3::ImportEntry game_leaf;
    game_leaf.index = 3u;
    game_leaf.object_name = "LeafClass";
    game_leaf.package_index = -3;
    outlast::ue3::ImportEntry game_leaf_child;
    game_leaf_child.index = 4u;
    game_leaf_child.object_name = "LeafClassChild";
    game_leaf_child.package_index = -4;
    outlast::ue3::ExportEntry player_character;
    player_character.index = 0u;
    player_character.object_name = "PlayerCharacter";
    player_character.class_index = -4; // Imported LeafClass, physically owned by Leaf.
    auto game = make_catalog_package(
        "Game", 5u,
        {game_root, game_container, game_inner, game_leaf, game_leaf_child},
        {player_character});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(middle));
    catalog.add_package(std::move(leaf));
    catalog.add_package(std::move(game));

    const auto middle_imports = catalog.resolve_imports("Middle");
    const auto leaf_imports = catalog.resolve_imports("Leaf");
    const auto game_imports = catalog.resolve_imports("Game");
    require(middle_imports[1].status == ImportResolutionStatus::ResolvedExport &&
            middle_imports[1].target_package_id == "Core",
            "first imported outer did not resolve to Core");
    require(leaf_imports[2].status == ImportResolutionStatus::ResolvedExport &&
            leaf_imports[2].root_package_id == "Core" &&
            leaf_imports[2].target_package_id == "Middle" &&
            leaf_imports[2].target_export_index == 0,
            "second imported outer did not resolve to the intermediate owner");
    require(game_imports[3].status == ImportResolutionStatus::ResolvedExport &&
            game_imports[3].root_package_id == "Core" &&
            game_imports[3].target_package_id == "Leaf" &&
            game_imports[3].target_export_index == 1 &&
            game_imports[3].object_path.size() == 3u &&
            game_imports[3].object_path[0].name == "Container" &&
            game_imports[3].object_path[1].name == "Inner" &&
            game_imports[3].object_path[2].name == "LeafClass",
            "multi-package imported outer chain did not resolve to final owner");
    require(game_imports[4].status == ImportResolutionStatus::ResolvedExport &&
            game_imports[4].root_package_id == "Core" &&
            game_imports[4].target_package_id == "Leaf" &&
            game_imports[4].target_export_index == 2 &&
            game_imports[4].object_path.size() == 4u &&
            game_imports[4].object_path[2].name == "LeafClass" &&
            game_imports[4].object_path[3].name == "LeafClassChild",
            "local export descendant above an imported Outer was lost from its path");

    outlast::ue3::PackageObjectGraph property_graph;
    property_graph.import_node_count = 5u;
    property_graph.export_node_count = 1u;
    property_graph.edges.push_back({
        {outlast::ue3::PackageObjectKind::Export, 0u},
        outlast::ue3::PackageObjectRelation::TaggedPropertyReference,
        {outlast::ue3::PackageObjectKind::Import, 3u},
        "ClassReference",
        0
    });
    const auto property_resolution =
        catalog.resolve_tagged_property_references("Game", property_graph);
    require(property_resolution.size() == 1u &&
            property_resolution[0].root_package_id == "Core" &&
            property_resolution[0].target_package_id == "Leaf" &&
            property_resolution[0].target_export_index == 1,
            "ObjectProperty resolution lost the namespace root or physical owner");

    const auto hierarchy = catalog.resolve_export_class_hierarchies("Game");
    require(hierarchy.size() == 1u &&
            hierarchy[0].status == outlast::ue3::ClassHierarchyStatus::Complete &&
            hierarchy[0].classes.size() == 2u &&
            hierarchy[0].classes[0].package_id == "Leaf" &&
            hierarchy[0].classes[0].object_name == "LeafClass" &&
            hierarchy[0].classes[1].package_id == "Leaf" &&
            hierarchy[0].classes[1].object_name == "BaseClass",
            "ClassIndex/SuperIndex did not follow the physical owner package");
}

void test_cross_package_import_resolution_reports_ambiguous_global_owners() {
    using outlast::ue3::ImportResolutionStatus;

    outlast::ue3::ExportEntry container;
    container.index = 0u;
    container.object_name = "Container";
    container.package_index = 0;
    auto core = make_catalog_package("Core", 0u, {}, {container});

    outlast::ue3::ImportEntry extension_root;
    extension_root.index = 0u;
    extension_root.object_name = "Core";
    extension_root.package_index = 0;
    outlast::ue3::ImportEntry extension_container;
    extension_container.index = 1u;
    extension_container.object_name = "Container";
    extension_container.package_index = -1;
    outlast::ue3::ExportEntry nested;
    nested.index = 0u;
    nested.object_name = "Nested";
    nested.package_index = -2;
    auto extension_a = make_catalog_package(
        "ExtensionA", 2u, {extension_root, extension_container}, {nested});
    auto extension_b = make_catalog_package(
        "ExtensionB", 2u, {extension_root, extension_container}, {nested});

    outlast::ue3::ImportEntry game_root;
    game_root.index = 0u;
    game_root.object_name = "Core";
    game_root.package_index = 0;
    outlast::ue3::ImportEntry game_container;
    game_container.index = 1u;
    game_container.object_name = "Container";
    game_container.package_index = -1;
    outlast::ue3::ImportEntry game_nested;
    game_nested.index = 2u;
    game_nested.object_name = "Nested";
    game_nested.package_index = -2;
    auto game = make_catalog_package(
        "Game", 3u, {game_root, game_container, game_nested}, {});

    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(extension_a));
    catalog.add_package(std::move(extension_b));
    catalog.add_package(std::move(game));

    const auto resolutions = catalog.resolve_imports("Game");
    require(resolutions[2].status == ImportResolutionStatus::AmbiguousExport &&
            resolutions[2].root_package_id == "Core" &&
            resolutions[2].target_export_index == -1,
            "duplicate global export paths were not reported as ambiguous");
}

void test_cross_package_import_resolution_reports_invalid_target_export_chains() {
    outlast::ue3::ExportEntry cyclic_a;
    cyclic_a.index = 0u;
    cyclic_a.object_name = "CycleA";
    cyclic_a.package_index = 2;

    outlast::ue3::ExportEntry cyclic_b;
    cyclic_b.index = 1u;
    cyclic_b.object_name = "CycleB";
    cyclic_b.package_index = 1;

    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    outlast::ue3::ImportEntry missing;
    missing.index = 1u;
    missing.object_name = "CycleA";
    missing.package_index = -1;

    auto core = make_catalog_package("Core", 0u, {}, {cyclic_a, cyclic_b});
    auto source = make_catalog_package("Game", 2u, {root, missing}, {});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(core));
    catalog.add_package(std::move(source));

    const auto resolutions = catalog.resolve_imports("Game");
    require(resolutions[1].status ==
                outlast::ue3::ImportResolutionStatus::InvalidOuterChain,
            "cyclic target export outer chain was misreported as a missing export");
}

void test_cross_package_import_resolution_rejects_outer_cycles() {
    outlast::ue3::ImportEntry root;
    root.index = 0u;
    root.object_name = "Core";
    root.package_index = 0;

    outlast::ue3::ImportEntry cyclic_a;
    cyclic_a.index = 1u;
    cyclic_a.object_name = "A";
    cyclic_a.package_index = -3;

    outlast::ue3::ImportEntry cyclic_b;
    cyclic_b.index = 2u;
    cyclic_b.object_name = "B";
    cyclic_b.package_index = -2;

    auto source = make_catalog_package(
        "Source", 3u, {root, cyclic_a, cyclic_b}, {});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(source));
    const auto resolutions = catalog.resolve_imports("Source");
    require(resolutions[1].status ==
                outlast::ue3::ImportResolutionStatus::InvalidOuterChain &&
            resolutions[2].status ==
                outlast::ue3::ImportResolutionStatus::InvalidOuterChain,
            "cyclic import outer chain was not rejected");
}

void test_package_catalog_rejects_duplicate_package_ids() {
    auto first = make_catalog_package("Core", 0u, {}, {});
    auto second = make_catalog_package("core", 0u, {}, {});
    outlast::ue3::PackageCatalog catalog;
    catalog.add_package(std::move(first));
    bool rejected = false;
    try {
        catalog.add_package(std::move(second));
    } catch (const outlast::ue3::PackageError&) {
        rejected = true;
    }
    require(rejected, "package catalog accepted duplicate case-insensitive package IDs");
}

void test_object_graph_rejects_invalid_package_index() {
    bool rejected_positive = false;
    try {
        (void)outlast::ue3::resolve_package_index(2, 1u, 1u);
    } catch (const outlast::ue3::PackageError&) {
        rejected_positive = true;
    }
    require(rejected_positive, "object graph accepted a package index past the export table");

    bool rejected_negative = false;
    try {
        (void)outlast::ue3::resolve_package_index(-2, 1u, 1u);
    } catch (const outlast::ue3::PackageError&) {
        rejected_negative = true;
    }
    require(rejected_negative, "object graph accepted a package index past the import table");

    bool rejected_minimum = false;
    try {
        (void)outlast::ue3::resolve_package_index(
            std::numeric_limits<std::int32_t>::min(), 1u, 1u);
    } catch (const outlast::ue3::PackageError&) {
        rejected_minimum = true;
    }
    require(rejected_minimum, "object graph did not safely reject INT32_MIN");
}

void test_rejects_bad_dependency_package_reference() {
    const auto fixture = build_zlib_export_fixture(-1, -2);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    bool rejected = false;
    try {
        (void)reader.read_dependency_table();
    } catch (const outlast::ue3::PackageError&) {
        rejected = true;
    }
    require(rejected, "invalid dependency package reference was accepted");
}

void test_rejects_bad_export_object_reference() {
    const auto fixture = build_zlib_export_fixture(2);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto names = reader.read_name_table();

    bool rejected = false;
    try {
        (void)reader.read_export_table(names);
    } catch (const outlast::ue3::PackageError&) {
        rejected = true;
    }
    require(rejected, "invalid export object reference was accepted");
}

void test_rejects_bad_import_name_index() {
    const auto fixture = build_zlib_fixture(true);
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());
    const auto names = reader.read_name_table();

    bool rejected = false;
    try {
        (void)reader.read_import_table(names);
    } catch (const outlast::ue3::PackageError&) {
        rejected = true;
    }
    require(rejected, "invalid FName import reference was accepted");
}

void test_rejects_out_of_bounds_read() {
    const auto fixture = build_zlib_fixture();
    TemporaryPackage file(fixture.file);
    outlast::ue3::PackageReader reader(file.path());

    bool rejected = false;
    try {
        (void)reader.read_at(1'000'000u, 1u);
    } catch (const outlast::ue3::PackageError&) {
        rejected = true;
    }
    require(rejected, "out-of-bounds logical read was accepted");
}

}  // namespace

int main() {
    try {
        test_zlib_package_summary_and_tables();
        test_lzo_package_summary_and_tables();
        test_lzo_full_multiblock_verification();
        test_ue3_export_records_and_serial_data();
        test_outlast_860_2_export_and_dependency_tables();
        test_ue3_tagged_property_headers_and_native_tail();
        test_tagged_property_parser_rejects_malformed_serial_data();
        test_struct_property_decoding_is_conservative_for_unknown_layouts();
        test_typed_property_values_reject_invalid_widths_and_references();
        test_class_property_decoding_and_graph_edge();
        test_name_property_resolves_package_name_table_string();
        test_uenum_native_tail_decoding();
        test_native_only_uenum_layout_probe_profiles_prefix_words();
        test_byte_enum_symbolic_resolution();
        test_byte_property_without_enum_remains_plain_byte();
        test_package_object_graph_and_signed_package_indices();
        test_package_object_graph_resolves_export_targets();
        test_tagged_property_object_references_extend_the_package_graph();
        test_catalog_resolves_tagged_property_references_to_package_exports();
        test_catalog_rejects_malformed_tagged_property_graph_edges();
        test_cross_package_import_resolution_by_outer_path();
        test_cross_package_import_resolution_follows_local_export_outers();
        test_cross_package_import_resolution_rejects_mixed_outer_cycles();
        test_package_catalog_rejects_invalid_export_outer_reference();
        test_cross_package_import_resolution_reports_ambiguous_exports();
        test_cross_package_import_resolution_reports_missing_and_unsupported_paths();
        test_cross_package_import_resolution_resolves_exports_nested_under_imported_outers();
        test_cross_package_import_resolution_follows_multiple_imported_outers();
        test_cross_package_import_resolution_reports_ambiguous_global_owners();
        test_cross_package_import_resolution_reports_invalid_target_export_chains();
        test_cross_package_import_resolution_rejects_outer_cycles();
        test_package_catalog_rejects_duplicate_package_ids();
        test_catalog_resolves_export_archetypes_across_package_owners();
        test_catalog_resolves_archetype_template_chains_and_cycles();
        test_catalog_resolves_cross_package_class_hierarchies();
        test_reflection_export_kind_classification();
        test_package_catalog_rejects_invalid_class_and_super_references();
        test_object_graph_rejects_invalid_package_index();
        test_rejects_bad_dependency_package_reference();
        test_rejects_bad_export_object_reference();
        test_recognizes_real_outlast_lzo_chunk_map_without_decoding_game_data();
        test_rejects_bad_import_name_index();
        test_rejects_out_of_bounds_read();
        std::cout << "PASS: Outlast UE3 package parser tests\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
