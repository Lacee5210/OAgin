#include "oagin/shadows/pe32_image.h"

#include <cstdint>
#include <exception>
#include <functional>
#include <iostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace {
using oagin::shadows::DataModuleInfo;
using oagin::shadows::Pe32Image;
using oagin::shadows::Pe32Error;
using oagin::shadows::inspect_data_module;

constexpr std::size_t kFileSize = 0x1200;
constexpr std::size_t kNtOffset = 0x80;
constexpr std::size_t kOptionalOffset = 0x98;
constexpr std::size_t kSectionOffset = 0x178;
constexpr std::size_t kRawOffset = 0x200;

void put16(std::vector<std::uint8_t>& bytes, std::size_t offset, std::uint16_t value) {
    bytes.at(offset) = static_cast<std::uint8_t>(value & 0xffu);
    bytes.at(offset + 1) = static_cast<std::uint8_t>((value >> 8) & 0xffu);
}

void put32(std::vector<std::uint8_t>& bytes, std::size_t offset, std::uint32_t value) {
    bytes.at(offset) = static_cast<std::uint8_t>(value & 0xffu);
    bytes.at(offset + 1) = static_cast<std::uint8_t>((value >> 8) & 0xffu);
    bytes.at(offset + 2) = static_cast<std::uint8_t>((value >> 16) & 0xffu);
    bytes.at(offset + 3) = static_cast<std::uint8_t>((value >> 24) & 0xffu);
}

std::size_t rva_offset(std::uint32_t rva) {
    return kRawOffset + static_cast<std::size_t>(rva - 0x1000u);
}

void put_rva32(std::vector<std::uint8_t>& bytes, std::uint32_t rva, std::uint32_t value) {
    put32(bytes, rva_offset(rva), value);
}

void put_rva16(std::vector<std::uint8_t>& bytes, std::uint32_t rva, std::uint16_t value) {
    put16(bytes, rva_offset(rva), value);
}

void put_rva_string(std::vector<std::uint8_t>& bytes, std::uint32_t rva, const std::string& value) {
    const std::size_t offset = rva_offset(rva);
    for (std::size_t index = 0; index < value.size(); ++index) {
        bytes.at(offset + index) = static_cast<std::uint8_t>(value[index]);
    }
    bytes.at(offset + value.size()) = 0;
}

std::vector<std::uint8_t> make_pe32() {
    std::vector<std::uint8_t> bytes(kFileSize, 0);
    bytes[0] = 'M';
    bytes[1] = 'Z';
    put32(bytes, 0x3c, static_cast<std::uint32_t>(kNtOffset));
    bytes[kNtOffset] = 'P';
    bytes[kNtOffset + 1] = 'E';

    const std::size_t file_header = kNtOffset + 4;
    put16(bytes, file_header, 0x014c);  // I386
    put16(bytes, file_header + 2, 1);
    put16(bytes, file_header + 16, 0x00e0);
    put16(bytes, file_header + 18, 0x210e);

    put16(bytes, kOptionalOffset, 0x010b);  // PE32
    put32(bytes, kOptionalOffset + 16, 0x1000);  // entry RVA
    put32(bytes, kOptionalOffset + 28, 0x00400000);  // image base
    put32(bytes, kOptionalOffset + 32, 0x1000);  // section alignment
    put32(bytes, kOptionalOffset + 36, 0x0200);  // file alignment
    put32(bytes, kOptionalOffset + 56, 0x2000);  // SizeOfImage
    put32(bytes, kOptionalOffset + 60, 0x0200);  // SizeOfHeaders
    put32(bytes, kOptionalOffset + 92, 16);  // data directories
    put32(bytes, kOptionalOffset + 96, 0x1100);  // export RVA
    put32(bytes, kOptionalOffset + 100, 0x0100);  // export size

    const std::string section_name = ".all";
    for (std::size_t index = 0; index < section_name.size(); ++index) {
        bytes[kSectionOffset + index] = static_cast<std::uint8_t>(section_name[index]);
    }
    put32(bytes, kSectionOffset + 8, 0x1000);  // virtual size
    put32(bytes, kSectionOffset + 12, 0x1000);  // virtual address
    put32(bytes, kSectionOffset + 16, 0x1000);  // raw size
    put32(bytes, kSectionOffset + 20, 0x0200);  // raw offset
    put32(bytes, kSectionOffset + 36, 0xe0000020);  // code, execute, read, write

    // IMAGE_EXPORT_DIRECTORY at RVA 0x1100.
    put_rva32(bytes, 0x1110, 1);  // ordinal base
    put_rva32(bytes, 0x1114, 2);  // NumberOfFunctions
    put_rva32(bytes, 0x1118, 2);  // NumberOfNames
    put_rva32(bytes, 0x111c, 0x1140);  // AddressOfFunctions
    put_rva32(bytes, 0x1120, 0x1148);  // AddressOfNames
    put_rva32(bytes, 0x1124, 0x1150);  // AddressOfNameOrdinals

    put_rva32(bytes, 0x1140, 0x1200);
    put_rva32(bytes, 0x1144, 0x1210);
    put_rva32(bytes, 0x1148, 0x1160);
    put_rva32(bytes, 0x114c, 0x1180);
    put_rva16(bytes, 0x1150, 0);
    put_rva16(bytes, 0x1152, 1);
    put_rva_string(bytes, 0x1160, "GetTheDataStub");
    put_rva_string(bytes, 0x1180, "GetLevelStub");
    return bytes;
}

std::vector<std::uint8_t> make_pe32_with_data_section() {
    auto bytes = make_pe32();
    bytes.resize(0x1400, 0);
    put16(bytes, kNtOffset + 4 + 2, 2);  // Two sections.
    put32(bytes, kOptionalOffset + 56, 0x3000);  // SizeOfImage.

    const std::size_t section = kSectionOffset + 40;
    const std::string name = ".data";
    for (std::size_t index = 0; index < name.size(); ++index) {
        bytes[section + index] = static_cast<std::uint8_t>(name[index]);
    }
    put32(bytes, section + 8, 0x0200);   // VirtualSize.
    put32(bytes, section + 12, 0x2000);  // VirtualAddress.
    put32(bytes, section + 16, 0x0200);  // SizeOfRawData.
    put32(bytes, section + 20, 0x1200);  // PointerToRawData.
    put32(bytes, section + 36, 0xc0000040u);  // Readable, writable, non-executable.

    put32(bytes, 0x1200, 0x00402050u);  // Absolute VA to readable data.
    put32(bytes, 0x1204, 0x2060u);      // Image-base-relative target RVA.
    put32(bytes, 0x1208, 0x00401000u);  // Points to executable code; ignored.
    put32(bytes, 0x120c, 0x2900u);      // Not backed by a readable section; ignored.
    put32(bytes, 0x1210, 0xfffffff0u);  // Outside image; ignored.
    return bytes;
}

std::string data_name(unsigned index) {
    std::ostringstream stream;
    stream << "DATA";
    if (index < 10) stream << '0';
    stream << index << ".DLL";
    return stream.str();
}

struct TestRunner {
    int passed = 0;
    int failed = 0;

    void check(const std::string& name, const std::function<void()>& test) {
        try {
            test();
            ++passed;
            std::cout << "PASS " << name << '\n';
        } catch (const std::exception& error) {
            ++failed;
            std::cerr << "FAIL " << name << ": " << error.what() << '\n';
        }
    }
};

void expect_rejected(const std::string& name, const std::function<void()>& action) {
    try {
        action();
    } catch (const Pe32Error&) {
        return;
    }
    throw std::runtime_error(name + " was unexpectedly accepted");
}

}  // namespace

int main() {
    TestRunner runner;

    runner.check("accepts synthetic PE32/I386 image and required exports", [] {
        const auto bytes = make_pe32();
        const auto image = Pe32Image::parse("DATA00.DLL", bytes.data(), bytes.size());
        if (image.machine() != 0x014c || image.image_base() != 0x00400000 ||
            image.size_of_image() != 0x2000 || image.exports().size() != 2) {
            throw std::runtime_error("parsed PE32 metadata differs from fixture");
        }
        const auto* data = image.find_export("GetTheDataStub");
        const auto* level = image.find_export("GetLevelStub");
        if (!data || !level || !data->executable || !level->executable ||
            data->forwarded || level->forwarded || data->rva != 0x1200 || level->rva != 0x1210) {
            throw std::runtime_error("required exports were not classified correctly");
        }
        if (image.rva_to_file_offset(0x1200) != 0x400) {
            throw std::runtime_error("RVA-to-file mapping is incorrect");
        }
    });

    runner.check("finds absolute and image-base-relative pointers in readable data", [] {
        const auto bytes = make_pe32_with_data_section();
        const auto image = Pe32Image::parse("DATA00.DLL", bytes.data(), bytes.size());
        const auto scan = image.scan_readable_data_pointers();
        if (scan.truncated || scan.bytes_scanned != 0x200 ||
            scan.candidates.size() != 2 || scan.absolute_candidates != 1 ||
            scan.image_base_relative_candidates != 1) {
            throw std::runtime_error("pointer scan counts differ from the synthetic fixture");
        }
        if (scan.candidates[0].source_rva != 0x2000 ||
            scan.candidates[0].target_rva != 0x2050 ||
            scan.candidates[0].encoding != oagin::shadows::Pe32PointerEncoding::AbsoluteVirtualAddress ||
            scan.candidates[1].source_rva != 0x2004 ||
            scan.candidates[1].target_rva != 0x2060 ||
            scan.candidates[1].encoding != oagin::shadows::Pe32PointerEncoding::ImageBaseRelative) {
            throw std::runtime_error("pointer scan resolved unexpected source/target RVAs");
        }
    });

    runner.check("bounds pointer scan work and candidate count", [] {
        const auto bytes = make_pe32_with_data_section();
        const auto image = Pe32Image::parse("DATA00.DLL", bytes.data(), bytes.size());
        const auto scan = image.scan_readable_data_pointers(8, 1);
        if (!scan.truncated || scan.bytes_scanned > 8 ||
            scan.candidates.size() != 1) {
            throw std::runtime_error("pointer scan did not respect configured limits");
        }
        const auto empty = image.scan_readable_data_pointers(0, 0);
        if (!empty.truncated || empty.bytes_scanned != 0 || !empty.candidates.empty()) {
            throw std::runtime_error("zero-budget scan was not safely rejected as truncated");
        }
    });

    runner.check("ignores non-readable data sections as pointer scan sources", [] {
        auto bytes = make_pe32_with_data_section();
        put32(bytes, kSectionOffset + 40 + 36, 0x80000040u);  // No IMAGE_SCN_MEM_READ flag.
        const auto image = Pe32Image::parse("DATA00.DLL", bytes.data(), bytes.size());
        const auto scan = image.scan_readable_data_pointers();
        if (scan.bytes_scanned != 0 || !scan.candidates.empty()) {
            throw std::runtime_error("non-readable data section was scanned");
        }
    });

    runner.check("accepts DATA00-DATA31 one module at a time", [] {
        const auto bytes = make_pe32();
        for (unsigned index = 0; index < 32; ++index) {
            const DataModuleInfo info = inspect_data_module(data_name(index), bytes.data(), bytes.size());
            if (info.module_index != index || info.named_export_count != 2 ||
                info.image_base != 0x00400000 || info.size_of_image != 0x2000) {
                throw std::runtime_error("DATA module metadata mismatch at index " + std::to_string(index));
            }
        }
    });

    runner.check("accepts case-insensitive DATA module basename", [] {
        const auto bytes = make_pe32();
        const auto result = inspect_data_module("user/game/data07.dll", bytes.data(), bytes.size());
        if (result.module_index != 7) throw std::runtime_error("case-insensitive basename failed");
    });

    runner.check("rejects missing MZ signature", [] {
        auto bytes = make_pe32();
        bytes[0] = 'X';
        expect_rejected("bad DOS signature", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects out-of-file PE header offset", [] {
        auto bytes = make_pe32();
        put32(bytes, 0x3c, 0xfffffff0u);
        expect_rejected("bad PE offset", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects non-I386 machine", [] {
        auto bytes = make_pe32();
        put16(bytes, kNtOffset + 4, 0x8664);
        expect_rejected("PE32+ machine", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects PE32+ optional header", [] {
        auto bytes = make_pe32();
        put16(bytes, kOptionalOffset, 0x020b);
        expect_rejected("PE32+ header", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects truncated section raw data", [] {
        auto bytes = make_pe32();
        put32(bytes, kSectionOffset + 20, 0xfffff000u);
        expect_rejected("truncated section", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects export function count above safety cap", [] {
        auto bytes = make_pe32();
        put_rva32(bytes, 0x1114, 0x10001u);
        expect_rejected("oversized export table", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });


    runner.check("rejects incomplete export directory", [] {
        auto bytes = make_pe32();
        put32(bytes, kOptionalOffset + 96, 0);
        expect_rejected("missing export directory", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects header RVA arrays that extend into section data", [] {
        auto bytes = make_pe32();
        put_rva32(bytes, 0x1120, 0x01fcu);  // Name pointer array in headers, crossing SizeOfHeaders.
        expect_rejected("header-crossing array", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects non-terminated export names", [] {
        auto bytes = make_pe32();
        put_rva32(bytes, 0x1148, 0x1fff);
        bytes[rva_offset(0x1fff)] = 'X';
        expect_rejected("unterminated export", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects invalid export ordinal index", [] {
        auto bytes = make_pe32();
        put_rva16(bytes, 0x1150, 2);
        expect_rejected("invalid export ordinal", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects duplicate export names", [] {
        auto bytes = make_pe32();
        put_rva32(bytes, 0x114c, 0x1160);
        expect_rejected("duplicate export names", [&] { (void)Pe32Image::parse("bad.dll", bytes.data(), bytes.size()); });
    });

    runner.check("rejects forwarded required loader export", [] {
        auto bytes = make_pe32();
        put_rva32(bytes, 0x1140, 0x1175);  // Inside export-directory range.
        expect_rejected("forwarded loader export", [&] { (void)inspect_data_module("DATA00.DLL", bytes.data(), bytes.size()); });
    });

    runner.check("rejects non-executable required loader export", [] {
        auto bytes = make_pe32();
        put32(bytes, kSectionOffset + 36, 0x40000040u);  // Readable initialized data; no execute bit.
        expect_rejected("non-executable loader export", [&] { (void)inspect_data_module("DATA00.DLL", bytes.data(), bytes.size()); });
    });

    runner.check("rejects missing required export", [] {
        auto bytes = make_pe32();
        put_rva_string(bytes, 0x1180, "GetOtherStub");
        expect_rejected("missing loader export", [&] { (void)inspect_data_module("DATA00.DLL", bytes.data(), bytes.size()); });
    });

    runner.check("rejects invalid DATA module names and indices", [] {
        const auto bytes = make_pe32();
        for (const std::string name : {"DATA32.DLL", "DATA99.DLL", "DATA1.DLL", "OTHER00.DLL"}) {
            expect_rejected(name, [&] { (void)inspect_data_module(name, bytes.data(), bytes.size()); });
        }
    });

    runner.check("rejects null and truncated buffers", [] {
        expect_rejected("null buffer", [] { (void)Pe32Image::parse("null.dll", nullptr, 64); });
        const auto bytes = make_pe32();
        expect_rejected("truncated buffer", [&] { (void)Pe32Image::parse("short.dll", bytes.data(), 16); });
    });

    std::cout << "SUMMARY passed=" << runner.passed << " failed=" << runner.failed << '\n';
    return runner.failed == 0 ? 0 : 1;
}
