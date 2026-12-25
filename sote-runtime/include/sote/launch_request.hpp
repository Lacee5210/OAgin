#pragma once

#include <string>
#include <string_view>

namespace sote {

// Extract one string-valued JSON member without exposing a JSON library across
// the ABI. Duplicate keys, malformed escapes and non-string values are rejected.
bool extract_json_string_member(std::string_view json,
                                std::string_view member_name,
                                std::string& value,
                                std::string& error);

}  // namespace sote
