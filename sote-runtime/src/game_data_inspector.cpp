#include "sote/game_data_inspector.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <limits>
#include <string>
#include <system_error>
#include <utility>

namespace sote {
namespace {

std::string lowercase(std::string value) {
    for (char& character : value) {
        character = static_cast<char>(
            std::tolower(static_cast<unsigned char>(character)));
    }
    return value;
}

std::uint16_t u16_at(const std::uint8_t* bytes, std::size_t offset) {
    return static_cast<std::uint16_t>(
        static_cast<std::uint16_t>(bytes[offset]) |
        (static_cast<std::uint16_t>(bytes[offset + 1u]) << 8u));
}

std::uint32_t u32_at(const std::uint8_t* bytes, std::size_t offset) {
    return static_cast<std::uint32_t>(bytes[offset]) |
        (static_cast<std::uint32_t>(bytes[offset + 1u]) << 8u) |
        (static_cast<std::uint32_t>(bytes[offset + 2u]) << 16u) |
        (static_cast<std::uint32_t>(bytes[offset + 3u]) << 24u);
}

bool read_bytes(const std::filesystem::path& path,
                std::uint64_t offset,
                std::uint8_t* destination,
                std::size_t count) {
    std::ifstream stream(path, std::ios::binary);
    if (!stream) return false;
    if (offset > static_cast<std::uint64_t>(
                     std::numeric_limits<std::streamoff>::max()) ||
        count > static_cast<std::size_t>(
                    std::numeric_limits<std::streamsize>::max())) {
        return false;
    }
    stream.seekg(static_cast<std::streamoff>(offset), std::ios::beg);
    if (!stream) return false;
    stream.read(reinterpret_cast<char*>(destination),
                static_cast<std::streamsize>(count));
    return stream.gcount() == static_cast<std::streamsize>(count);
}

bool is_regular_non_link(const std::filesystem::path& path) {
    std::error_code error;
    const auto status = std::filesystem::symlink_status(path, error);
    return !error && !std::filesystem::is_symlink(status) &&
           std::filesystem::is_regular_file(status);
}

bool is_directory_non_link(const std::filesystem::path& path) {
    std::error_code error;
    const auto status = std::filesystem::symlink_status(path, error);
    return !error && !std::filesystem::is_symlink(status) &&
           std::filesystem::is_directory(status);
}

bool is_pe32_i386(const std::filesystem::path& path) {
    std::error_code error;
    const std::uint64_t size = std::filesystem::file_size(path, error);
    if (error || size < 0x40u) return false;

    std::array<std::uint8_t, 0x40> dos{};
    if (!read_bytes(path, 0u, dos.data(), dos.size())) return false;
    if (dos[0] != static_cast<std::uint8_t>('M') ||
        dos[1] != static_cast<std::uint8_t>('Z')) {
        return false;
    }

    const std::uint64_t pe_offset = u32_at(dos.data(), 0x3Cu);
    if (pe_offset > size || size - pe_offset < 26u) return false;

    std::array<std::uint8_t, 26> pe_header{};
    if (!read_bytes(path, pe_offset, pe_header.data(), pe_header.size())) return false;
    if (pe_header[0] != static_cast<std::uint8_t>('P') ||
        pe_header[1] != static_cast<std::uint8_t>('E') ||
        pe_header[2] != 0u || pe_header[3] != 0u) {
        return false;
    }

    const std::uint16_t machine = u16_at(pe_header.data(), 4u);
    const std::uint16_t section_count = u16_at(pe_header.data(), 6u);
    const std::uint16_t optional_size = u16_at(pe_header.data(), 20u);
    const std::uint16_t optional_magic = u16_at(pe_header.data(), 24u);
    if (machine != 0x014Cu || section_count == 0u || section_count > 96u ||
        optional_size < 96u || optional_magic != 0x010Bu) {
        return false;
    }
    return static_cast<std::uint64_t>(optional_size) <=
           size - pe_offset - 24u;
}

bool has_prefix(const std::filesystem::path& path,
                const std::array<std::uint8_t, 12>& expected,
                std::size_t count) {
    std::array<std::uint8_t, 12> actual{};
    return read_bytes(path, 0u, actual.data(), count) &&
           std::equal(actual.begin(), actual.begin() +
               static_cast<std::ptrdiff_t>(count), expected.begin());
}

bool is_smush_anim(const std::filesystem::path& path) {
    const std::array<std::uint8_t, 12> signature{
        'A', 'N', 'I', 'M', 0u, 0u, 0u, 0u, 'A', 'H', 'D', 'R'};
    return has_prefix(path, signature, signature.size());
}

bool is_bitmap(const std::filesystem::path& path) {
    const std::array<std::uint8_t, 12> signature{
        'B', 'M', 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    return has_prefix(path, signature, 2u);
}

bool is_wave(const std::filesystem::path& path) {
    const std::array<std::uint8_t, 12> signature{
        'R', 'I', 'F', 'F', 0u, 0u, 0u, 0u, 'W', 'A', 'V', 'E'};
    return has_prefix(path, signature, signature.size());
}

bool is_ogg(const std::filesystem::path& path) {
    const std::array<std::uint8_t, 12> signature{
        'O', 'g', 'g', 'S', 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    return has_prefix(path, signature, 4u);
}

void add_issue(InstallInspection& result, std::string issue) {
    result.issues.push_back(std::move(issue));
}

}  // namespace

InstallInspection inspect_game_data(const std::filesystem::path& game_directory) {
    InstallInspection result;
    if (!is_directory_non_link(game_directory)) {
        add_issue(result, "Game data root is missing, is not a directory, or is a symbolic link.");
        return result;
    }

    const auto sdata = game_directory / "Sdata";
    if (!is_directory_non_link(sdata)) {
        add_issue(result, "The required Sdata directory is missing or unsafe.");
        return result;
    }

    std::array<bool, 32> found_modules{};
    std::error_code error;
    for (std::filesystem::directory_iterator it(sdata, error), end;
         !error && it != end; it.increment(error)) {
        const auto status = it->symlink_status(error);
        if (error) break;
        if (std::filesystem::is_symlink(status) ||
            !std::filesystem::is_regular_file(status)) {
            continue;
        }
        const std::string name = lowercase(it->path().filename().string());
        if (name.size() != 10u || name.compare(0u, 4u, "data") != 0 ||
            name.compare(6u, 4u, ".dll") != 0 ||
            !std::isdigit(static_cast<unsigned char>(name[4])) ||
            !std::isdigit(static_cast<unsigned char>(name[5]))) {
            continue;
        }
        const unsigned int index =
            static_cast<unsigned int>(name[4] - '0') * 10u +
            static_cast<unsigned int>(name[5] - '0');
        if (index >= found_modules.size()) continue;
        if (found_modules[index]) {
            add_issue(result, "A duplicate DATAxx.DLL resource module was found.");
            continue;
        }
        found_modules[index] = true;
        if (is_pe32_i386(it->path())) {
            ++result.valid_data_module_count;
        } else {
            add_issue(result, "A DATAxx.DLL resource module is not a valid PE32/I386 container.");
        }
    }
    if (error) {
        add_issue(result, "Could not enumerate the Sdata directory safely.");
    }
    for (std::size_t index = 0u; index < found_modules.size(); ++index) {
        if (!found_modules[index]) {
            add_issue(result, "A required DATA00.DLL through DATA31.DLL resource module is missing.");
            break;
        }
    }
    if (result.valid_data_module_count != result.expected_data_module_count) {
        add_issue(result, "The complete 32-module PE32 resource set is not available.");
    }

    error.clear();
    std::filesystem::recursive_directory_iterator it(
        sdata, std::filesystem::directory_options::none, error);
    const std::filesystem::recursive_directory_iterator end;
    while (!error && it != end) {
        const auto status = it->symlink_status(error);
        if (error) break;
        if (std::filesystem::is_symlink(status)) {
            add_issue(result, "A symbolic link was found inside Sdata; inspection stopped.");
            it.disable_recursion_pending();
        } else if (std::filesystem::is_regular_file(status)) {
            const std::string extension = lowercase(it->path().extension().string());
            if (extension == ".san") {
                ++result.san_file_count;
                if (is_smush_anim(it->path())) ++result.recognized_smush_san_count;
            } else if (extension == ".bmp") {
                ++result.bitmap_file_count;
                if (is_bitmap(it->path())) ++result.recognized_bitmap_count;
            } else if (extension == ".wav") {
                ++result.wave_file_count;
                if (is_wave(it->path())) ++result.recognized_wave_count;
            } else if (extension == ".ogg") {
                ++result.ogg_file_count;
                if (is_ogg(it->path())) ++result.recognized_ogg_count;
            }
        }
        it.increment(error);
    }
    if (error) {
        add_issue(result, "Could not enumerate the Sdata asset tree safely.");
    }
    if (result.san_file_count > 0u && result.recognized_smush_san_count == 0u) {
        add_issue(result, "SAN files were found, but no SMUSH ANIM/AHDR header was recognized.");
    }
    result.valid = result.issues.empty() &&
                   result.valid_data_module_count == result.expected_data_module_count &&
                   result.recognized_smush_san_count > 0u;
    return result;
}

}  // namespace sote
