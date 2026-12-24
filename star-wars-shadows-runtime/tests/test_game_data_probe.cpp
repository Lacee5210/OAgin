#include "sote/game_data_probe.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <vector>
namespace {
void write_u16(std::vector<std::uint8_t>& bytes, std::size_t offset, std::uint16_t value) {
    bytes[offset] = static_cast<std::uint8_t>(value & 0xffU);
    bytes[offset + 1] = static_cast<std::uint8_t>((value >> 8U) & 0xffU);
}
void write_u32(std::vector<std::uint8_t>& bytes, std::size_t offset, std::uint32_t value) {
    bytes[offset] = static_cast<std::uint8_t>(value & 0xffU);
    bytes[offset + 1] = static_cast<std::uint8_t>((value >> 8U) & 0xffU);
    bytes[offset + 2] = static_cast<std::uint8_t>((value >> 16U) & 0xffU);
    bytes[offset + 3] = static_cast<std::uint8_t>((value >> 24U) & 0xffU);
}
std::vector<std::uint8_t> make_data_module_pe32() {
    std::vector<std::uint8_t> bytes(0x600, 0);
    bytes[0] = 'M'; bytes[1] = 'Z';
    write_u32(bytes, 0x3c, 0x80);
    std::memcpy(bytes.data() + 0x80, "PE\0\0", 4);
    write_u16(bytes, 0x84, 0x014c);
    write_u16(bytes, 0x86, 1);
    write_u32(bytes, 0x88, 0x12345678);
    write_u16(bytes, 0x94, 0x00e0);
    const std::size_t optional = 0x98;
    write_u16(bytes, optional, 0x010b);
    write_u32(bytes, optional + 60, 0x200);
    write_u32(bytes, optional + 92, 16);
    write_u32(bytes, optional + 96, 0x1000);
    write_u32(bytes, optional + 100, 0x100);
    const std::size_t section = optional + 0x00e0;
    std::memcpy(bytes.data() + section, ".edata", 6);
    write_u32(bytes, section + 8, 0x400);
    write_u32(bytes, section + 12, 0x1000);
    write_u32(bytes, section + 16, 0x400);
    write_u32(bytes, section + 20, 0x200);
    const std::size_t exports = 0x200;
    write_u32(bytes, exports + 20, 2);
    write_u32(bytes, exports + 24, 2);
    write_u32(bytes, exports + 28, 0x1038);
    write_u32(bytes, exports + 32, 0x1040);
    write_u32(bytes, exports + 36, 0x1048);
    write_u32(bytes, 0x238, 0x1090);
    write_u32(bytes, 0x23c, 0x1094);
    write_u32(bytes, 0x240, 0x1060);
    write_u32(bytes, 0x244, 0x1080);
    write_u16(bytes, 0x248, 0);
    write_u16(bytes, 0x24a, 1);
    std::memcpy(bytes.data() + 0x260, "GetTheDataStub", sizeof("GetTheDataStub"));
    std::memcpy(bytes.data() + 0x280, "GetLevelStub", sizeof("GetLevelStub"));
    return bytes;
}
}  // namespace
int main() {
    const std::array<std::uint8_t, 16> san = {'A','N','I','M',0,0,0,0,'A','H','D','R',0,0,0,0};
    assert(oagin::sote::inspect_san_header(san.data(), san.size()).status == oagin::sote::SanProbeStatus::recognized_smush_anim);
    assert(oagin::sote::inspect_san_header(san.data(), 8).status == oagin::sote::SanProbeStatus::truncated);
    auto wrong_san = san; wrong_san[8] = 'X';
    assert(oagin::sote::inspect_san_header(wrong_san.data(), wrong_san.size()).status == oagin::sote::SanProbeStatus::not_smush_anim);
    auto pe = make_data_module_pe32();
    const auto probe = oagin::sote::inspect_data_module_pe32(pe.data(), pe.size());
    assert(probe.status == oagin::sote::PeProbeStatus::valid_named_exports);
    assert(probe.machine == 0x014c && probe.timestamp == 0x12345678);
    assert(probe.export_function_count == 2 && probe.named_export_count == 2);
    assert(probe.has_get_the_data_stub && probe.has_get_level_stub);
    auto invalid_ordinal = make_data_module_pe32(); write_u16(invalid_ordinal, 0x24a, 2);
    assert(oagin::sote::inspect_data_module_pe32(invalid_ordinal.data(), invalid_ordinal.size()).status == oagin::sote::PeProbeStatus::malformed);
    auto not_pe = pe; not_pe[0] = 'N';
    assert(oagin::sote::inspect_data_module_pe32(not_pe.data(), not_pe.size()).status == oagin::sote::PeProbeStatus::not_pe);
    return 0;
}
