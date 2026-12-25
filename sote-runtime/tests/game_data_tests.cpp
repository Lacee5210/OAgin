#include "sote/game_data_inspector.hpp"
#include "sote/launch_request.hpp"

#include <array>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void write_u16(std::vector<std::uint8_t>& bytes, std::size_t offset,
               std::uint16_t value) {
    bytes.at(offset) = static_cast<std::uint8_t>(value & 0xFFu);
    bytes.at(offset + 1u) = static_cast<std::uint8_t>(value >> 8u);
}

void write_u32(std::vector<std::uint8_t>& bytes, std::size_t offset,
               std::uint32_t value) {
    write_u16(bytes, offset, static_cast<std::uint16_t>(value & 0xFFFFu));
    write_u16(bytes, offset + 2u, static_cast<std::uint16_t>(value >> 16u));
}

void write_file(const std::filesystem::path& path,
                const std::vector<std::uint8_t>& bytes) {
    std::filesystem::create_directories(path.parent_path());
    std::ofstream output(path, std::ios::binary);
    if (!output) throw std::runtime_error("Could not create fixture file.");
    output.write(reinterpret_cast<const char*>(bytes.data()),
                 static_cast<std::streamsize>(bytes.size()));
    if (!output) throw std::runtime_error("Could not write fixture file.");
}

std::vector<std::uint8_t> make_pe32_fixture() {
    std::vector<std::uint8_t> bytes(512u, 0u);
    bytes[0] = 'M';
    bytes[1] = 'Z';
    write_u32(bytes, 0x3Cu, 64u);
    bytes[64] = 'P';
    bytes[65] = 'E';
    write_u16(bytes, 68u, 0x014Cu);
    write_u16(bytes, 70u, 1u);
    write_u16(bytes, 84u, 0x00E0u);
    write_u16(bytes, 88u, 0x010Bu);
    return bytes;
}

struct TemporaryDirectory {
    std::filesystem::path path;
    TemporaryDirectory() {
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        path = std::filesystem::temp_directory_path() /
            ("sote-native-test-" + std::to_string(stamp));
        std::filesystem::create_directories(path);
    }
    ~TemporaryDirectory() {
        std::error_code error;
        std::filesystem::remove_all(path, error);
    }
};

void create_valid_installation(const std::filesystem::path& root) {
    const auto data_root = root / "Sdata";
    for (unsigned int index = 0u; index < 32u; ++index) {
        const std::string number =
            (index < 10u ? "0" : "") + std::to_string(index);
        write_file(data_root / ("DATA" + number + ".DLL"), make_pe32_fixture());
    }

    write_file(data_root / "L00LOGO.SAN", {
        'A','N','I','M',0u,0u,0u,0u,'A','H','D','R'
    });
    write_file(data_root / "TITLE.BMP", {'B','M',0u,0u});
    write_file(data_root / "TITLE.WAV", {
        'R','I','F','F',0u,0u,0u,0u,'W','A','V','E'
    });
    write_file(data_root / "MUSIC" / "TRACK.OGG", {
        'O','g','g','S',0u,0u,0u,0u
    });
}

void test_recognizes_pc_11_resource_inventory() {
    TemporaryDirectory directory;
    create_valid_installation(directory.path);
    const auto result = sote::inspect_game_data(directory.path);
    require(result.valid, "A complete synthetic PC 1.1 data fixture was rejected.");
    require(result.valid_data_module_count == 32u,
            "The complete DATA00-DATA31 PE32/I386 set was not recognized.");
    require(result.recognized_smush_san_count == 1u,
            "The SMUSH ANIM/AHDR header was not recognized.");
    require(result.recognized_bitmap_count == 1u,
            "The BMP signature was not recognized.");
    require(result.recognized_wave_count == 1u,
            "The RIFF/WAVE signature was not recognized.");
    require(result.recognized_ogg_count == 1u,
            "The OggS signature was not recognized.");
}

void test_rejects_missing_resource_module() {
    TemporaryDirectory directory;
    create_valid_installation(directory.path);
    std::filesystem::remove(directory.path / "Sdata" / "DATA17.DLL");
    const auto result = sote::inspect_game_data(directory.path);
    require(!result.valid, "An installation missing a DATAxx module was accepted.");
    require(result.valid_data_module_count == 31u,
            "Missing DATAxx module accounting is incorrect.");
    require(!result.issues.empty(), "Missing DATAxx module did not produce a diagnostic.");
}

void test_rejects_duplicate_resource_module() {
    TemporaryDirectory directory;
    create_valid_installation(directory.path);
    write_file(directory.path / "Sdata" / "data00.dll", make_pe32_fixture());
    const auto result = sote::inspect_game_data(directory.path);
    require(!result.valid, "A duplicate DATA00.DLL resource module was accepted.");
    require(result.valid_data_module_count == 32u,
            "Duplicate DATAxx module accounting must not inflate the unique module count.");
}

void test_rejects_non_pe32_data_module() {
    TemporaryDirectory directory;
    create_valid_installation(directory.path);
    write_file(directory.path / "Sdata" / "DATA00.DLL", {'M','Z',0u,0u});
    const auto result = sote::inspect_game_data(directory.path);
    require(!result.valid, "A non-PE DATAxx file was accepted.");
    require(result.valid_data_module_count == 31u,
            "Invalid PE32 module accounting is incorrect.");
}

void test_rejects_unrecognized_smush_stream() {
    TemporaryDirectory directory;
    create_valid_installation(directory.path);
    write_file(directory.path / "Sdata" / "L00LOGO.SAN", {'N','O','P','E'});
    const auto result = sote::inspect_game_data(directory.path);
    require(!result.valid, "A SAN file without the observed ANIM/AHDR signature was accepted.");
}

void test_rejects_symlinked_sdata_directory() {
    TemporaryDirectory directory;
    const auto outside = directory.path / "outside";
    create_valid_installation(outside);
    std::filesystem::create_directory_symlink(
        outside / "Sdata", directory.path / "Sdata");
    const auto result = sote::inspect_game_data(directory.path);
    require(!result.valid, "A symbolic-link Sdata directory was accepted.");
}

void test_extracts_game_directory_from_launch_json() {
    const std::string json =
        R"({"schemaVersion":1,"hostApiVersion":1,"engineId":"star-wars-shadows","gameId":"shadows-of-the-empire-pc","gameDirectory":"/data/user/0/oagin/files/Game\u0020Data","saveDirectory":"/save"})";
    std::string value;
    std::string error;
    require(sote::extract_json_string_member(
                json, "engineId", value, error) && value == "star-wars-shadows",
            "The SOTE engineId launch field was not extracted.");
    require(sote::extract_json_string_member(
                json, "gameId", value, error) && value == "shadows-of-the-empire-pc",
            "The SOTE gameId launch field was not extracted.");
    require(sote::extract_json_string_member(
                json, "gameDirectory", value, error),
            "The gameDirectory launch field was not extracted.");
    require(value == "/data/user/0/oagin/files/Game Data",
            "The gameDirectory JSON escape was not decoded.");
}

void test_rejects_ambiguous_or_malformed_launch_json() {
    std::string value;
    std::string error;
    const std::string duplicate =
        R"({"gameDirectory":"/first","gameDirectory":"/second"})";
    require(!sote::extract_json_string_member(
                duplicate, "gameDirectory", value, error),
            "A duplicate gameDirectory launch field was accepted.");
    const std::string invalid =
        R"({"gameDirectory":"/bad\uD800"})";
    require(!sote::extract_json_string_member(
                invalid, "gameDirectory", value, error),
            "An unpaired JSON high surrogate was accepted.");
}

}  // namespace

int main() {
    try {
        test_recognizes_pc_11_resource_inventory();
        test_rejects_missing_resource_module();
        test_rejects_duplicate_resource_module();
        test_rejects_non_pe32_data_module();
        test_rejects_unrecognized_smush_stream();
        test_rejects_symlinked_sdata_directory();
        test_extracts_game_directory_from_launch_json();
        test_rejects_ambiguous_or_malformed_launch_json();
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
    std::cout << "PASS: SOTE native data and launch-request tests passed.\n";
    return 0;
}
