#include "outlast/ue3/package_reader.hpp"
#include "lzokay.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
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

void append_fstring(Bytes& bytes, const std::string& value) {
    append_i32(bytes, static_cast<std::int32_t>(value.size() + 1u));
    bytes.insert(bytes.end(), value.begin(), value.end());
    bytes.push_back(0u);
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

Fixture build_zlib_fixture(bool invalid_import_name = false, bool use_lzo = false) {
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
    const std::uint32_t name_offset = 129u;
    const std::uint32_t import_offset =
        name_offset + static_cast<std::uint32_t>(name_table.size());
    const std::uint32_t export_offset =
        import_offset + static_cast<std::uint32_t>(imports.size());

    Bytes compressed;
    if (use_lzo) {
        compressed.resize(lzokay::compress_worst_size(virtual_payload.size()));
        std::size_t compressed_size = compressed.size();
        lzokay::Dict<> dictionary;
        const auto result = lzokay::compress(
            virtual_payload.data(), virtual_payload.size(),
            compressed.data(), compressed.size(), compressed_size, dictionary);
        require(result == lzokay::EResult::Success, "LZO fixture compression failed");
        compressed.resize(compressed_size);
    } else {
        compressed = zlib_compress(virtual_payload);
    }
    constexpr std::uint32_t physical_chunk_offset = 145u;
    const std::uint32_t chunk_physical_size =
        16u + 8u + static_cast<std::uint32_t>(compressed.size());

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
    append_u32(file, 4096u);         // one block
    append_u32(file, static_cast<std::uint32_t>(compressed.size()));
    append_u32(file, static_cast<std::uint32_t>(virtual_payload.size()));
    append_u32(file, static_cast<std::uint32_t>(compressed.size()));
    append_u32(file, static_cast<std::uint32_t>(virtual_payload.size()));
    file.insert(file.end(), compressed.begin(), compressed.end());
    require(file.size() == prefix.size() + chunk_physical_size,
            "synthetic compressed chunk size mismatch");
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

    const auto names = reader.read_name_table();
    const auto imports = reader.read_import_table(names);
    require(names.size() == 3u && names[2].value == "Core", "LZO FName parsing failed");
    require(imports.size() == 1u && imports[0].class_package == "Core",
            "LZO import table parsing failed");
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
        (void)reader.read_at(129u, 1u);
    } catch (const outlast::ue3::PackageError& error) {
        lzo_reported = std::string(error.what()).find("LZO1X") != std::string::npos;
    }
    require(lzo_reported, "native reader did not fail clearly for unsupported LZO1X");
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
