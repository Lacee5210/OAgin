#include "oagin/shadows/pe32_image.h"

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace {
constexpr std::uintmax_t kMaximumInputBytes = 512u * 1024u * 1024u;

int fail(const std::string& message) {
    std::cerr << "FAIL: " << message << '\n';
    return 2;
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 2 || argv[1] == nullptr) {
        return fail("usage: oagin_shadows_data_probe <DATAxx.DLL>");
    }

    const std::filesystem::path input_path(argv[1]);
    std::error_code file_error;
    const std::uintmax_t file_size = std::filesystem::file_size(input_path, file_error);
    if (file_error || file_size == 0) {
        return fail("input file is missing, empty, or unreadable");
    }
    if (file_size > kMaximumInputBytes ||
        file_size > static_cast<std::uintmax_t>(std::numeric_limits<std::size_t>::max()) ||
        file_size > static_cast<std::uintmax_t>(std::numeric_limits<std::streamsize>::max())) {
        return fail("input file exceeds the 512 MiB safety limit");
    }

    std::ifstream input(input_path, std::ios::binary);
    if (!input) {
        return fail("could not open input file");
    }

    std::vector<std::uint8_t> bytes(static_cast<std::size_t>(file_size));
    input.read(reinterpret_cast<char*>(bytes.data()),
               static_cast<std::streamsize>(bytes.size()));
    if (!input || input.gcount() != static_cast<std::streamsize>(bytes.size())) {
        return fail("input file changed or ended during the bounded read");
    }

    try {
        const auto info = oagin::shadows::inspect_data_module(
            input_path.filename().string(), bytes.data(), bytes.size());
        const auto image = oagin::shadows::Pe32Image::parse(
            input_path.filename().string(), bytes.data(), bytes.size());
        const auto pointers = image.scan_readable_data_pointers();
        std::cout << "PASS: DATA";
        if (info.module_index < 10) {
            std::cout << '0';
        }
        std::cout << static_cast<unsigned>(info.module_index)
                  << ".DLL is PE32/I386; named exports=" << info.named_export_count
                  << "; both required loader exports are valid"
                  << "; data_pointer_candidates=" << pointers.candidates.size()
                  << "; absolute=" << pointers.absolute_candidates
                  << "; image_base_relative=" << pointers.image_base_relative_candidates
                  << "; scanned_bytes=" << pointers.bytes_scanned
                  << "; truncated=" << (pointers.truncated ? "true" : "false") << ".\n";
    } catch (const oagin::shadows::Pe32Error& error) {
        return fail(std::string("PE32/DATA validation rejected the input: ") + error.what());
    } catch (const std::exception&) {
        return fail("unexpected reader error");
    }
    return 0;
}
