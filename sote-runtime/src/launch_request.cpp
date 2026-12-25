#include "sote/launch_request.hpp"

#include <cstdint>
#include <string>
#include <string_view>

namespace sote {
namespace {

bool hex_value(char value, std::uint32_t& result) {
    if (value >= '0' && value <= '9') {
        result = static_cast<std::uint32_t>(value - '0');
        return true;
    }
    if (value >= 'a' && value <= 'f') {
        result = static_cast<std::uint32_t>(value - 'a') + 10u;
        return true;
    }
    if (value >= 'A' && value <= 'F') {
        result = static_cast<std::uint32_t>(value - 'A') + 10u;
        return true;
    }
    return false;
}

bool read_hex_quad(std::string_view input, std::size_t& position,
                   std::uint32_t& codepoint) {
    if (position > input.size() || input.size() - position < 4u) return false;
    codepoint = 0u;
    for (unsigned int index = 0u; index < 4u; ++index) {
        std::uint32_t digit = 0u;
        if (!hex_value(input[position++], digit)) return false;
        codepoint = (codepoint << 4u) | digit;
    }
    return true;
}

void append_utf8(std::uint32_t codepoint, std::string& output) {
    if (codepoint <= 0x7Fu) {
        output.push_back(static_cast<char>(codepoint));
    } else if (codepoint <= 0x7FFu) {
        output.push_back(static_cast<char>(0xC0u | (codepoint >> 6u)));
        output.push_back(static_cast<char>(0x80u | (codepoint & 0x3Fu)));
    } else if (codepoint <= 0xFFFFu) {
        output.push_back(static_cast<char>(0xE0u | (codepoint >> 12u)));
        output.push_back(static_cast<char>(0x80u | ((codepoint >> 6u) & 0x3Fu)));
        output.push_back(static_cast<char>(0x80u | (codepoint & 0x3Fu)));
    } else {
        output.push_back(static_cast<char>(0xF0u | (codepoint >> 18u)));
        output.push_back(static_cast<char>(0x80u | ((codepoint >> 12u) & 0x3Fu)));
        output.push_back(static_cast<char>(0x80u | ((codepoint >> 6u) & 0x3Fu)));
        output.push_back(static_cast<char>(0x80u | (codepoint & 0x3Fu)));
    }
}

bool parse_json_string(std::string_view input, std::size_t& position,
                       std::string& output, std::string& error) {
    if (position >= input.size() || input[position] != '"') {
        error = "Expected a JSON string.";
        return false;
    }
    ++position;
    output.clear();
    while (position < input.size()) {
        const unsigned char current =
            static_cast<unsigned char>(input[position++]);
        if (current == static_cast<unsigned char>('"')) return true;
        if (current < 0x20u) {
            error = "A JSON string contains an unescaped control character.";
            return false;
        }
        if (current != static_cast<unsigned char>('\')) {
            output.push_back(static_cast<char>(current));
            continue;
        }
        if (position >= input.size()) {
            error = "A JSON string ends in an incomplete escape.";
            return false;
        }
        const char escaped = input[position++];
        switch (escaped) {
            case '"': output.push_back('"'); break;
            case '\\': output.push_back('\\'); break;
            case '/': output.push_back('/'); break;
            case 'b': output.push_back('\b'); break;
            case 'f': output.push_back('\f'); break;
            case 'n': output.push_back('\n'); break;
            case 'r': output.push_back('\r'); break;
            case 't': output.push_back('\t'); break;
            case 'u': {
                std::uint32_t codepoint = 0u;
                if (!read_hex_quad(input, position, codepoint)) {
                    error = "A JSON Unicode escape is malformed.";
                    return false;
                }
                if (codepoint >= 0xD800u && codepoint <= 0xDBFFu) {
                    if (position > input.size() || input.size() - position < 6u ||
                        input[position] != '\\' || input[position + 1u] != 'u') {
                        error = "A JSON high surrogate has no low-surrogate pair.";
                        return false;
                    }
                    position += 2u;
                    std::uint32_t low = 0u;
                    if (!read_hex_quad(input, position, low) ||
                        low < 0xDC00u || low > 0xDFFFu) {
                        error = "A JSON low-surrogate escape is invalid.";
                        return false;
                    }
                    codepoint = 0x10000u +
                        (((codepoint - 0xD800u) << 10u) | (low - 0xDC00u));
                } else if (codepoint >= 0xDC00u && codepoint <= 0xDFFFu) {
                    error = "A JSON low surrogate appears without a high surrogate.";
                    return false;
                }
                append_utf8(codepoint, output);
                break;
            }
            default:
                error = "A JSON string contains an unsupported escape.";
                return false;
        }
    }
    error = "A JSON string is not terminated.";
    return false;
}

void skip_whitespace(std::string_view input, std::size_t& position) {
    while (position < input.size()) {
        const char value = input[position];
        if (value != ' ' && value != '\t' && value != '\r' && value != '\n') break;
        ++position;
    }
}

}  // namespace

bool extract_json_string_member(std::string_view json,
                                std::string_view member_name,
                                std::string& value,
                                std::string& error) {
    std::size_t position = 0u;
    unsigned int matches = 0u;
    std::string candidate;
    value.clear();
    error.clear();

    while (position < json.size()) {
        if (json[position] != '"') {
            ++position;
            continue;
        }
        std::string token;
        if (!parse_json_string(json, position, token, error)) return false;
        if (token != member_name) continue;

        ++matches;
        if (matches > 1u) {
            error = "The launch request contains a duplicate string member.";
            return false;
        }
        skip_whitespace(json, position);
        if (position >= json.size() || json[position++] != ':') {
            error = "The requested JSON member has no colon separator.";
            return false;
        }
        skip_whitespace(json, position);
        if (!parse_json_string(json, position, candidate, error)) return false;
    }

    if (matches != 1u || candidate.empty()) {
        error = "The launch request is missing a non-empty gameDirectory string.";
        return false;
    }
    value = std::move(candidate);
    return true;
}

}  // namespace sote
