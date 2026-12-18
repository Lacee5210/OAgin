#include <oagin/core_plugin_api_v1.h>

#include <android/keycodes.h>
#include <android/log.h>
#include <android/native_window.h>

#include "d3d9_bridge.h"
#include "guest_runtime.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <stdexcept>
#include <unistd.h>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {
namespace fs = std::filesystem;

constexpr char kEngineId[] = "nfsmw-pc";
constexpr char kDisplayName[] = "Need for Speed: Most Wanted (PC)";
constexpr uint64_t kSupportedSpeedExeBytes = 6029312;
constexpr uint32_t kNoScanCode = std::numeric_limits<uint32_t>::max();

thread_local std::string g_create_error;

void appendUtf8(std::string& output, uint32_t codepoint) {
    if (codepoint <= 0x7f) {
        output.push_back(static_cast<char>(codepoint));
    } else if (codepoint <= 0x7ff) {
        output.push_back(static_cast<char>(0xc0 | (codepoint >> 6)));
        output.push_back(static_cast<char>(0x80 | (codepoint & 0x3f)));
    } else if (codepoint <= 0xffff) {
        output.push_back(static_cast<char>(0xe0 | (codepoint >> 12)));
        output.push_back(static_cast<char>(0x80 | ((codepoint >> 6) & 0x3f)));
        output.push_back(static_cast<char>(0x80 | (codepoint & 0x3f)));
    } else if (codepoint <= 0x10ffff) {
        output.push_back(static_cast<char>(0xf0 | (codepoint >> 18)));
        output.push_back(static_cast<char>(0x80 | ((codepoint >> 12) & 0x3f)));
        output.push_back(static_cast<char>(0x80 | ((codepoint >> 6) & 0x3f)));
        output.push_back(static_cast<char>(0x80 | (codepoint & 0x3f)));
    } else {
        throw std::runtime_error("Invalid Unicode code point in Core launch JSON.");
    }
}

uint32_t parseHex4(const char* value) {
    uint32_t result = 0;
    for (unsigned i = 0; i < 4; ++i) {
        const unsigned char c = static_cast<unsigned char>(value[i]);
        result <<= 4;
        if (c >= '0' && c <= '9') result |= c - '0';
        else if (c >= 'a' && c <= 'f') result |= c - 'a' + 10;
        else if (c >= 'A' && c <= 'F') result |= c - 'A' + 10;
        else throw std::runtime_error("Malformed Unicode escape in Core launch JSON.");
    }
    return result;
}

std::string jsonStringField(const char* json, const std::string& key) {
    if (!json) throw std::runtime_error("Core launch JSON is null.");
    const std::string needle = "\"" + key + "\"";
    const std::string source(json);
    const auto found = source.find(needle);
    if (found == std::string::npos) throw std::runtime_error("Core launch JSON is missing " + key + ".");
    size_t position = found + needle.size();
    while (position < source.size() && std::isspace(static_cast<unsigned char>(source[position]))) ++position;
    if (position >= source.size() || source[position++] != ':')
        throw std::runtime_error("Malformed Core launch JSON field: " + key + ".");
    while (position < source.size() && std::isspace(static_cast<unsigned char>(source[position]))) ++position;
    if (position >= source.size() || source[position++] != '"')
        throw std::runtime_error("Core launch JSON field must be a string: " + key + ".");

    std::string result;
    while (position < source.size()) {
        const unsigned char c = static_cast<unsigned char>(source[position++]);
        if (c == '"') return result;
        if (c < 0x20) throw std::runtime_error("Control character in Core launch JSON string.");
        if (c != '\\') {
            result.push_back(static_cast<char>(c));
            continue;
        }
        if (position >= source.size()) break;
        const char escaped = source[position++];
        switch (escaped) {
            case '"': result.push_back('"'); break;
            case '\\': result.push_back('\\'); break;
            case '/': result.push_back('/'); break;
            case 'b': result.push_back('\b'); break;
            case 'f': result.push_back('\f'); break;
            case 'n': result.push_back('\n'); break;
            case 'r': result.push_back('\r'); break;
            case 't': result.push_back('\t'); break;
            case 'u': {
                if (position + 4 > source.size()) throw std::runtime_error("Truncated Unicode escape in Core launch JSON.");
                uint32_t codepoint = parseHex4(source.c_str() + position);
                position += 4;
                if (codepoint >= 0xd800 && codepoint <= 0xdbff) {
                    if (position + 6 > source.size() || source[position] != '\\' || source[position + 1] != 'u')
                        throw std::runtime_error("Unpaired UTF-16 high surrogate in Core launch JSON.");
                    const uint32_t low = parseHex4(source.c_str() + position + 2);
                    if (low < 0xdc00 || low > 0xdfff)
                        throw std::runtime_error("Invalid UTF-16 surrogate pair in Core launch JSON.");
                    position += 6;
                    codepoint = 0x10000 + ((codepoint - 0xd800) << 10) + (low - 0xdc00);
                } else if (codepoint >= 0xdc00 && codepoint <= 0xdfff) {
                    throw std::runtime_error("Unpaired UTF-16 low surrogate in Core launch JSON.");
                }
                appendUtf8(result, codepoint);
                break;
            }
            default: throw std::runtime_error("Unsupported escape in Core launch JSON.");
        }
    }
    throw std::runtime_error("Unterminated Core launch JSON string: " + key + ".");
}

uint64_t parseNetworkIdentity(const std::string& value) {
    if (value.size() != 16) {
        throw std::runtime_error("Need for Speed network identity must be 16 hexadecimal characters.");
    }
    uint64_t result = 0;
    for (unsigned char c : value) {
        result <<= 4;
        if (c >= '0' && c <= '9') result |= static_cast<uint64_t>(c - '0');
        else if (c >= 'a' && c <= 'f') result |= static_cast<uint64_t>(c - 'a' + 10);
        else throw std::runtime_error("Need for Speed network identity contains invalid hexadecimal data.");
    }
    if (result == 0) throw std::runtime_error("Need for Speed network identity must not be zero.");
    return result;
}

std::string lowerAscii(std::string value) {
    std::transform(value.begin(), value.end(), value.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return value;
}

fs::path findChildCaseInsensitive(const fs::path& directory, const std::string& wanted) {
    std::error_code error;
    if (!fs::is_directory(directory, error) || error) return {};
    for (fs::directory_iterator it(directory, error), end; !error && it != end; it.increment(error)) {
        if (lowerAscii(it->path().filename().string()) == lowerAscii(wanted)) return it->path();
    }
    return {};
}

bool hasChild(const fs::path& directory) {
    std::error_code error;
    fs::directory_iterator it(directory, error);
    return !error && it != fs::directory_iterator();
}

bool isX86Pe32(const fs::path& file) {
    std::ifstream input(file, std::ios::binary);
    if (!input) return false;
    std::array<unsigned char, 64> dos{};
    input.read(reinterpret_cast<char*>(dos.data()), static_cast<std::streamsize>(dos.size()));
    if (input.gcount() != static_cast<std::streamsize>(dos.size()) || dos[0] != 'M' || dos[1] != 'Z') return false;
    const uint32_t peOffset = uint32_t(dos[0x3c]) | (uint32_t(dos[0x3d]) << 8)
            | (uint32_t(dos[0x3e]) << 16) | (uint32_t(dos[0x3f]) << 24);
    if (peOffset > 16u * 1024u * 1024u) return false;
    input.seekg(static_cast<std::streamoff>(peOffset), std::ios::beg);
    std::array<unsigned char, 26> pe{};
    input.read(reinterpret_cast<char*>(pe.data()), static_cast<std::streamsize>(pe.size()));
    if (input.gcount() != static_cast<std::streamsize>(pe.size())) return false;
    const bool signature = pe[0] == 'P' && pe[1] == 'E' && pe[2] == 0 && pe[3] == 0;
    const uint16_t machine = uint16_t(pe[4]) | (uint16_t(pe[5]) << 8);
    const uint16_t optionalMagic = uint16_t(pe[24]) | (uint16_t(pe[25]) << 8);
    return signature && machine == 0x014c && optionalMagic == 0x010b;
}

struct GameFiles {
    fs::path root;
    fs::path executable;
    fs::path d3dx;
};

GameFiles validateGameDirectory(const std::string& suppliedPath) {
    if (suppliedPath.empty()) throw std::runtime_error("The PC game folder path is empty.");
    std::error_code error;
    fs::path root = fs::canonical(fs::path(suppliedPath), error);
    if (error || !fs::is_directory(root, error) || error)
        throw std::runtime_error("The PC game folder does not exist or is not accessible.");

    const fs::path executable = findChildCaseInsensitive(root, "Speed.exe");
    if (executable.empty() || !fs::is_regular_file(executable, error) || error)
        throw std::runtime_error("PC game data is incomplete: Speed.exe is missing.");
    if (fs::file_size(executable, error) != kSupportedSpeedExeBytes || error)
        throw std::runtime_error("Unsupported Speed.exe size. This Core targets the documented 2005 PC executable.");
    if (!isX86Pe32(executable))
        throw std::runtime_error("Speed.exe must be the supported x86 PE32 Windows executable.");

    const fs::path d3dx = findChildCaseInsensitive(root, "d3dx9_26.dll");
    if (d3dx.empty() || !fs::is_regular_file(d3dx, error) || error || !isX86Pe32(d3dx))
        throw std::runtime_error("PC game data is incomplete: the x86 PE32 d3dx9_26.dll is required.");

    for (const char* name : {"CARS", "FRONTEND", "GLOBAL", "LANGUAGES", "MOVIES", "NIS", "SOUND", "TRACKS"}) {
        const fs::path directory = findChildCaseInsensitive(root, name);
        if (directory.empty() || !fs::is_directory(directory, error) || error || !hasChild(directory))
            throw std::runtime_error(std::string("PC game data folder is missing or empty: ") + name + ".");
    }
    const fs::path sound = findChildCaseInsensitive(root, "SOUND");
    bool hasAbk = false;
    for (fs::recursive_directory_iterator it(sound, error), end; !error && it != end; it.increment(error)) {
        if (it->is_regular_file(error) && !error && lowerAscii(it->path().extension().string()) == ".abk") {
            hasAbk = true;
            break;
        }
    }
    if (!hasAbk) throw std::runtime_error("PC game data is incomplete: SOUND contains no .abk audio banks.");

    return {root, executable, d3dx};
}

bool isWithinOrEqual(const fs::path& child, const fs::path& parent) {
    const fs::path relative = child.lexically_relative(parent);
    if (relative.empty() || relative == ".") return true;
    const auto first = relative.begin();
    return first == relative.end() || *first != "..";
}

fs::path validatePersistentSaveDirectory(const std::string& suppliedPath, const fs::path& gameRoot) {
    if (suppliedPath.empty()) throw std::runtime_error("OAgin persistent save directory is missing.");
    std::error_code error;
    const fs::path saveRoot = fs::canonical(fs::path(suppliedPath), error);
    if (error || !fs::is_directory(saveRoot, error) || error)
        throw std::runtime_error("OAgin persistent save directory does not exist or is not accessible.");
    if (isWithinOrEqual(saveRoot, gameRoot) || isWithinOrEqual(gameRoot, saveRoot))
        throw std::runtime_error("OAgin persistent save directory must be separate from replaceable game-data staging.");
    if (access(saveRoot.c_str(), W_OK) != 0)
        throw std::runtime_error("OAgin persistent save directory is not writable.");
    return saveRoot;
}

void writeAdapterCache(const fs::path& cacheDirectory) {
    if (cacheDirectory.empty()) return;
    std::error_code error;
    fs::create_directories(cacheDirectory / "dxvk", error);
    if (error || access((cacheDirectory / "dxvk").c_str(), W_OK) != 0) return;
    setenv("DXVK_STATE_CACHE_PATH", (cacheDirectory / "dxvk").c_str(), 1);
    setenv("DXVK_STATE_CACHE", "1", 1);

    const fs::path config = cacheDirectory / "dxvk.conf";
    std::ofstream output(config, std::ios::trunc);
    if (output) {
        // Match the upstream PC port: expose the legacy Shadow Detail option.
        output << "d3d9.customVendorId = 10de\n"
                  "d3d9.customDeviceId = 0091\n"
                  "d3d9.customDeviceDesc = NVIDIA GeForce 7800 GTX\n";
        output.close();
        setenv("DXVK_CONFIG_FILE", config.c_str(), 1);
    }
    setenv("DXVK_LOG_PATH", "none", 1);
}

struct CoreInstance {
    OAginCoreHostServicesV1 host{};
    fs::path gameRoot;
    fs::path executable;
    fs::path saveRoot;
    std::mutex stateMutex;
    std::mutex inputMutex;
    std::mutex errorMutex;
    ANativeWindow* window = nullptr; // Borrowed from Core Host until surface_destroyed().
    int32_t surfaceWidth = 0;
    int32_t surfaceHeight = 0;
    bool paused = true;
    bool destroyed = false;
    bool guestStarted = false;
    std::thread guestThread;
    std::unordered_map<int32_t, uint32_t> touchKeys;
    std::unordered_map<int32_t, uint32_t> physicalKeys;
    std::array<uint16_t, 256> touchKeyCounts{};
    std::array<uint16_t, 256> physicalKeyCounts{};
    std::array<uint16_t, 256> padKeyCounts{};
    std::array<bool, 256> sentKeys{};
    std::array<bool, 256> padEmulatedSent{};
    std::array<float, 6> padAxes{};
    uint32_t padButtons = 0;
    int32_t padHatX = 0;
    int32_t padHatY = 0;
    std::array<bool, 16> padKeyDown{};
    bool padConnected = false;
    std::string error;

    void log(int32_t priority, const std::string& message) const {
        if (host.log) host.log(host.user_data, priority, "NFSMW-PC", message.c_str());
        else __android_log_print(priority, "NFSMW-PC", "%s", message.c_str());
    }

    void updateKey(uint32_t scan) {
        if (scan >= sentKeys.size()) return;
        const bool down = touchKeyCounts[scan] != 0 || physicalKeyCounts[scan] != 0
                || padKeyCounts[scan] != 0;
        if (sentKeys[scan] != down) {
            sentKeys[scan] = down;
            setGuestKey(scan, down);
        }
    }

    void updatePad() {
        const int32_t hatX = padKeyDown[14] ? -1 : padKeyDown[15] ? 1 : padHatX;
        const int32_t hatY = padKeyDown[12] ? -1 : padKeyDown[13] ? 1 : padHatY;
        setGuestPadConnected(padConnected);
        setGuestPad(padAxes.data(), padButtons, hatX, hatY);
    }

    void setPadEmulatedKey(uint32_t scan, bool down) {
        if (scan >= padEmulatedSent.size() || padEmulatedSent[scan] == down) return;
        padEmulatedSent[scan] = down;
        if (down) ++padKeyCounts[scan];
        else if (padKeyCounts[scan]) --padKeyCounts[scan];
        updateKey(scan);
    }

    void setTouchKey(int32_t pointerId, uint32_t scan) {
        auto previous = touchKeys.find(pointerId);
        if (previous != touchKeys.end() && previous->second == scan) return;
        if (previous != touchKeys.end()) {
            const uint32_t oldScan = previous->second;
            if (oldScan < touchKeyCounts.size() && touchKeyCounts[oldScan]) {
                --touchKeyCounts[oldScan];
                updateKey(oldScan);
            }
            touchKeys.erase(previous);
        }
        if (scan < touchKeyCounts.size()) {
            ++touchKeyCounts[scan];
            touchKeys.emplace(pointerId, scan);
            updateKey(scan);
        }
    }

    void releaseTouch(int32_t pointerId) { setTouchKey(pointerId, kNoScanCode); }

    void clearInput() {
        std::lock_guard<std::mutex> lock(inputMutex);
        for (const auto& item : touchKeys) {
            const uint32_t scan = item.second;
            if (scan < touchKeyCounts.size() && touchKeyCounts[scan]) {
                --touchKeyCounts[scan];
                updateKey(scan);
            }
        }
        touchKeys.clear();
        for (const auto& item : physicalKeys) {
            const uint32_t scan = item.second;
            if (scan < physicalKeyCounts.size() && physicalKeyCounts[scan]) {
                --physicalKeyCounts[scan];
                updateKey(scan);
            }
        }
        physicalKeys.clear();
        padAxes.fill(0.f);
        padButtons = 0;
        padHatX = padHatY = 0;
        for (uint32_t scan = 0; scan < padEmulatedSent.size(); ++scan) {
            if (padEmulatedSent[scan]) setPadEmulatedKey(scan, false);
        }
        padEmulatedSent.fill(false);
        padKeyCounts.fill(0);
        padKeyDown.fill(false);
        padConnected = false;
        updatePad();
        clearGuestInput();
        sentKeys.fill(false);
        touchKeyCounts.fill(0);
        physicalKeyCounts.fill(0);
    }
};

bool isGamepadSource(int32_t source) {
    constexpr int32_t kSourceGamepad = 0x00000401;
    constexpr int32_t kSourceDpad = 0x00000201;
    constexpr int32_t kSourceJoystick = 0x01000010;
    return (source & kSourceGamepad) == kSourceGamepad
            || (source & kSourceDpad) == kSourceDpad
            || (source & kSourceJoystick) == kSourceJoystick;
}

int padButtonIndex(int32_t keyCode) {
    switch (keyCode) {
        case AKEYCODE_BUTTON_A: case AKEYCODE_BUTTON_1: case AKEYCODE_DPAD_CENTER: return 0;
        case AKEYCODE_BUTTON_B: case AKEYCODE_BUTTON_2: return 1;
        case AKEYCODE_BUTTON_X: case AKEYCODE_BUTTON_3: return 2;
        case AKEYCODE_BUTTON_Y: case AKEYCODE_BUTTON_4: return 3;
        case AKEYCODE_BUTTON_L1: case AKEYCODE_BUTTON_5: return 4;
        case AKEYCODE_BUTTON_R1: case AKEYCODE_BUTTON_6: return 5;
        case AKEYCODE_BUTTON_L2: case AKEYCODE_BUTTON_7: return 6;
        case AKEYCODE_BUTTON_R2: case AKEYCODE_BUTTON_8: return 7;
        case AKEYCODE_BUTTON_START: case AKEYCODE_BUTTON_10: case AKEYCODE_MENU: return 8;
        case AKEYCODE_BUTTON_SELECT: case AKEYCODE_BUTTON_9: case AKEYCODE_BACK: return 9;
        case AKEYCODE_BUTTON_THUMBL: case AKEYCODE_BUTTON_11: return 10;
        case AKEYCODE_BUTTON_THUMBR: case AKEYCODE_BUTTON_12: return 11;
        case AKEYCODE_DPAD_UP: return 12;
        case AKEYCODE_DPAD_DOWN: return 13;
        case AKEYCODE_DPAD_LEFT: return 14;
        case AKEYCODE_DPAD_RIGHT: return 15;
        default: return -1;
    }
}

void refreshGamepad(CoreInstance& instance, bool driving) {
    const bool directInputAcquired = guestGamepadInUse();
    static constexpr unsigned kButtonOrder[] = {0, 1, 2, 3, 4, 5, 9, 8, 10, 11};
    instance.padButtons = 0;
    for (unsigned bit = 0; bit < 10; ++bit) {
        if (instance.padKeyDown[kButtonOrder[bit]]) instance.padButtons |= 1u << bit;
    }
    instance.padAxes[2] = (instance.padKeyDown[6] ? 1.f : 0.f)
            - (instance.padKeyDown[7] ? 1.f : 0.f);
    if (directInputAcquired) {
        for (uint32_t scan = 0; scan < instance.padEmulatedSent.size(); ++scan) {
            if (instance.padEmulatedSent[scan]) instance.setPadEmulatedKey(scan, false);
        }
        instance.padConnected = true;
        instance.updatePad();
        return;
    }

    instance.padConnected = false;
    instance.updatePad();
    std::array<bool, 256> desired{};
    const float leftX = instance.padAxes[0];
    const float leftY = instance.padAxes[1];
    auto past = [&](float value, uint32_t scan) {
        return value > (instance.padEmulatedSent[scan] ? 0.25f : 0.4f);
    };
    const int32_t hatX = instance.padHatX;
    const int32_t hatY = instance.padHatY;
    const bool left = instance.padKeyDown[14] || hatX < 0 || past(-leftX, 0xcb);
    const bool right = instance.padKeyDown[15] || hatX > 0 || past(leftX, 0xcd);
    const bool up = instance.padKeyDown[12] || hatY < 0;
    const bool down = instance.padKeyDown[13] || hatY > 0;
    desired[0xcb] = left;
    desired[0xcd] = right;
    if (driving) {
        desired[0xc8] = up || instance.padKeyDown[7];
        desired[0xd0] = down || instance.padKeyDown[6];
        desired[0x39] = instance.padKeyDown[0];
        desired[0x1c] = instance.padKeyDown[0];
        desired[0x38] = instance.padKeyDown[1];
        desired[0x9d] = instance.padKeyDown[2];
        desired[0x30] = instance.padKeyDown[3];
        desired[0x2e] = instance.padKeyDown[11];
        desired[0x2a] = instance.padKeyDown[5];
        desired[0x1d] = instance.padKeyDown[4];
        desired[0x01] = instance.padKeyDown[8] || instance.padKeyDown[9];
    } else {
        desired[0xc8] = up || past(-leftY, 0xc8);
        desired[0xd0] = down || past(leftY, 0xd0);
        desired[0x1c] = instance.padKeyDown[0] || instance.padKeyDown[8];
        desired[0x01] = instance.padKeyDown[1] || instance.padKeyDown[9];
        desired[0x39] = instance.padKeyDown[2];
        desired[0x2a] = instance.padKeyDown[3];
    }
    for (uint32_t scan = 0; scan < desired.size(); ++scan) {
        instance.setPadEmulatedKey(scan, desired[scan]);
    }
}

bool updateGamepadKey(CoreInstance& instance, int32_t keyCode, bool down) {
    const int button = padButtonIndex(keyCode);
    if (button < 0) return false;
    instance.padKeyDown[static_cast<size_t>(button)] = down;
    refreshGamepad(instance, guestDrivingControls());
    return true;
}

uint32_t mapAndroidKey(int32_t keyCode) {
    switch (keyCode) {
        case AKEYCODE_DPAD_UP: return 0xc8;
        case AKEYCODE_DPAD_DOWN: return 0xd0;
        case AKEYCODE_DPAD_LEFT: return 0xcb;
        case AKEYCODE_DPAD_RIGHT: return 0xcd;
        case AKEYCODE_ENTER: case AKEYCODE_NUMPAD_ENTER: return 0x1c;
        case AKEYCODE_ESCAPE: case AKEYCODE_BACK: return 0x01;
        case AKEYCODE_SPACE: return 0x39;
        case AKEYCODE_TAB: return 0x0f;
        case AKEYCODE_SHIFT_LEFT: case AKEYCODE_SHIFT_RIGHT: return 0x2a;
        case AKEYCODE_CTRL_LEFT: case AKEYCODE_CTRL_RIGHT: return 0x1d;
        case AKEYCODE_ALT_LEFT: case AKEYCODE_ALT_RIGHT: return 0x38;
        case AKEYCODE_R: return 0x13;
        case AKEYCODE_M: return 0x32;
        case AKEYCODE_C: return 0x2e;
        default: return kNoScanCode;
    }
}

uint32_t touchScanCode(float x, float y) {
    // Match the upstream landscape layout: upper-row menu tools, mid-left gear
    // and camera, lower-left steering, and right-side pedals.
    if (y < 0.14f) {
        if (x < 0.075f) return 0x01; // Pause / Escape.
        if (x < 0.145f) return 0x13; // Reset / R.
        if (x < 0.215f) return 0x32; // World map / M.
        if (x < 0.285f) return 0x0f; // Messages / Tab.
    }
    if (y >= 0.84f) {
        if (x < 0.135f) return 0xcb; // Steer left.
        if (x >= 0.145f && x < 0.265f) return 0xcd; // Steer right.
        if (x >= 0.265f && x < 0.36f) return 0x39; // Handbrake.
        if (x > 0.93f) return 0xc8; // Accelerator.
        if (x > 0.85f && x <= 0.93f) return 0xd0; // Brake / reverse.
        if (x > 0.72f && x <= 0.85f) return 0x38; // Nitrous.
    } else if (y >= 0.70f) {
        if (x < 0.11f) return 0x2a; // Shift up.
        if (x >= 0.11f && x < 0.18f) return 0x1d; // Shift down.
        if (x >= 0.18f && x < 0.26f) return 0x2e; // Camera.
        if (x > 0.72f) return 0x9d; // Speedbreaker.
    }
    return kNoScanCode;
}

void handleTouch(CoreInstance& instance, const OAginCoreInputEventV1& event) {
    const bool driving = guestDrivingControls();
    {
        std::lock_guard<std::mutex> inputLock(instance.inputMutex);
        refreshGamepad(instance, driving);
    }
    int32_t width = 0, height = 0;
    {
        std::lock_guard<std::mutex> stateLock(instance.stateMutex);
        width = instance.surfaceWidth;
        height = instance.surfaceHeight;
    }
    const int32_t action = event.action;
    if (action == 3) { // ACTION_CANCEL.
        std::lock_guard<std::mutex> lock(instance.inputMutex);
        std::vector<int32_t> pointers;
        pointers.reserve(instance.touchKeys.size());
        for (const auto& item : instance.touchKeys) pointers.push_back(item.first);
        for (int32_t pointer : pointers) instance.releaseTouch(pointer);
        if (!driving) setGuestPointer(0.f, 0.f, 2);
        return;
    }

    if (!driving) {
        const int phase = (action == 1 || action == 6) ? 2 : (action == 2 ? 1 : 0);
        setGuestPointer(width > 0 ? event.x / width : 0.f,
                        height > 0 ? event.y / height : 0.f,
                        phase);
        if (phase == 2) {
            std::lock_guard<std::mutex> lock(instance.inputMutex);
            instance.releaseTouch(event.pointer_id);
        }
        return;
    }

    const bool ended = action == 1 || action == 6;
    const uint32_t scan = ended ? kNoScanCode : touchScanCode(
            width > 0 ? event.x / width : 0.f,
            height > 0 ? event.y / height : 0.f);
    std::lock_guard<std::mutex> lock(instance.inputMutex);
    instance.setTouchKey(event.pointer_id, scan);
}

int32_t handleInput(void* opaque, const OAginCoreInputEventV1* event) {
    if (!opaque || !event || event->struct_size < sizeof(OAginCoreInputEventV1)) return 0;
    auto& instance = *static_cast<CoreInstance*>(opaque);
    {
        std::lock_guard<std::mutex> lock(instance.stateMutex);
        if (instance.destroyed || instance.paused) return 0;
    }

    if (event->type == OAGIN_CORE_INPUT_TOUCH) {
        handleTouch(instance, *event);
        return 1;
    }
    if (event->type == OAGIN_CORE_INPUT_KEY) {
        const bool down = event->action == 0;
        const bool up = event->action == 1;
        if (!down && !up) return 1;
        std::lock_guard<std::mutex> lock(instance.inputMutex);
        if (isGamepadSource(event->source)) {
            return updateGamepadKey(instance, event->key_code, down) ? 1 : 0;
        }
        auto previous = instance.physicalKeys.find(event->key_code);
        if (down) {
            if (previous == instance.physicalKeys.end()) {
                const uint32_t scan = mapAndroidKey(event->key_code);
                if (scan == kNoScanCode) return 0;
                instance.physicalKeys.emplace(event->key_code, scan);
                ++instance.physicalKeyCounts[scan];
                instance.updateKey(scan);
            }
        } else if (previous != instance.physicalKeys.end()) {
            const uint32_t scan = previous->second;
            instance.physicalKeys.erase(previous);
            if (scan < instance.physicalKeyCounts.size() && instance.physicalKeyCounts[scan]) {
                --instance.physicalKeyCounts[scan];
                instance.updateKey(scan);
            }
        }
        return 1;
    }
    if (event->type == OAGIN_CORE_INPUT_MOTION) {
        if (!isGamepadSource(event->source)) return 0;
        std::lock_guard<std::mutex> lock(instance.inputMutex);
        // ABI v1 forwards the left stick in X/Y and the right stick in Z/RZ.
        // L2/R2 stay digital until a later ABI carries analog trigger axes.
        instance.padAxes[0] = event->axis_x;
        instance.padAxes[1] = event->axis_y;
        instance.padAxes[3] = event->axis_z;
        instance.padAxes[4] = event->axis_rz;
        instance.padHatX = event->hat_x < -0.5f ? -1 : event->hat_x > 0.5f ? 1 : 0;
        instance.padHatY = event->hat_y < -0.5f ? -1 : event->hat_y > 0.5f ? 1 : 0;
        refreshGamepad(instance, guestDrivingControls());
        return 1;
    }
    return 0;
}

void startGuest(CoreInstance& instance) {
    if (instance.guestStarted || instance.executable.empty()) return;
    instance.guestStarted = true;
    try {
        instance.guestThread = std::thread([&instance] {
            try {
                const std::string executable = instance.executable.string();
                const std::string status = connectGuestRuntime(executable.c_str());
                instance.log(ANDROID_LOG_INFO, "Guest runtime ended: " + status);
                if (status.find("Arranque guest detenido:") == 0
                        || status.find("HLE pendiente:") != std::string::npos) {
                    std::lock_guard<std::mutex> lock(instance.errorMutex);
                    instance.error = status;
                }
            } catch (const std::exception& failure) {
                std::lock_guard<std::mutex> lock(instance.errorMutex);
                instance.error = std::string("Guest runtime exception: ") + failure.what();
            } catch (...) {
                std::lock_guard<std::mutex> lock(instance.errorMutex);
                instance.error = "Unknown guest runtime exception.";
            }
        });
    } catch (const std::exception& failure) {
        instance.guestStarted = false;
        std::lock_guard<std::mutex> lock(instance.errorMutex);
        instance.error = std::string("Could not start guest runtime thread: ") + failure.what();
    }
}

void updateWindow(CoreInstance& instance, ANativeWindow* window, int32_t width, int32_t height) {
    {
        std::lock_guard<std::mutex> lock(instance.stateMutex);
        if (instance.destroyed) return;
        instance.window = window;
        instance.surfaceWidth = width;
        instance.surfaceHeight = height;
        if (instance.paused) return;
    }
    setD3D9HostWindow(window);
    acknowledgeD3D9Surface(window != nullptr);
    if (window && width > 0 && height > 0) {
        setGuestDisplaySize(static_cast<unsigned>(width), static_cast<unsigned>(height));
        const float scale = std::min({1.f, 1280.f / static_cast<float>(width),
                                      720.f / static_cast<float>(height)});
        const unsigned renderWidth = std::max(320u, static_cast<unsigned>(width * scale));
        const unsigned renderHeight = std::max(240u, static_cast<unsigned>(height * scale));
        setD3D9RenderSize(renderWidth, renderHeight);
    }
}

int32_t createPlugin(const OAginCoreHostServicesV1* host, const char* launchJson, void** outInstance) {
    g_create_error.clear();
    if (outInstance) *outInstance = nullptr;
    try {
        if (!host || !outInstance || host->abi_version != OAGIN_CORE_HOST_ABI_V1
                || host->struct_size < sizeof(OAginCoreHostServicesV1)) {
            throw std::runtime_error("OAgin Core Host ABI v1 services are invalid.");
        }
        if (jsonStringField(launchJson, "engineId") != kEngineId
                || jsonStringField(launchJson, "gameId") != "nfsmw-pc") {
            throw std::runtime_error("Launch request is not for the Need for Speed: Most Wanted PC game.");
        }
        const GameFiles files = validateGameDirectory(jsonStringField(launchJson, "gameDirectory"));
        const fs::path saveRoot = validatePersistentSaveDirectory(
                jsonStringField(launchJson, "saveDirectory"), files.root);
        auto instance = std::make_unique<CoreInstance>();
        instance->host = *host;
        instance->gameRoot = files.root;
        instance->executable = files.executable;
        instance->saveRoot = saveRoot;
        setGuestSaveDirectory(instance->saveRoot.string());
        setGuestNetworkIdentity(parseNetworkIdentity(jsonStringField(launchJson, "networkIdentity")));
        const std::string cache = jsonStringField(launchJson, "cacheDirectory");
        writeAdapterCache(fs::path(cache));
        setGuestWidescreen(true);
        setGuestMods(false);
        setGuestLanguage("English");
        setGuestFrameLimit(60);
        setD3D9Compatibility(false, 2);
        setGuestPaused(true);
        instance->log(ANDROID_LOG_INFO, "PC data accepted; waiting for the OAgin Surface before guest startup.");
        *outInstance = instance.release();
        return 0;
    } catch (const std::exception& failure) {
        g_create_error = failure.what();
        return -1;
    } catch (...) {
        g_create_error = "Unknown error while creating the Need for Speed: Most Wanted PC Core.";
        return -1;
    }
}

void surfaceCreated(void* opaque, ANativeWindow* window) {
    if (!opaque || !window) return;
    auto& instance = *static_cast<CoreInstance*>(opaque);
    const int32_t width = ANativeWindow_getWidth(window);
    const int32_t height = ANativeWindow_getHeight(window);
    {
        std::lock_guard<std::mutex> lock(instance.stateMutex);
        if (instance.destroyed) return;
        instance.window = window;
        instance.surfaceWidth = width;
        instance.surfaceHeight = height;
        instance.paused = false;
    }
    setD3D9HostWindow(window);
    acknowledgeD3D9Surface(true);
    if (width > 0 && height > 0) {
        setGuestDisplaySize(static_cast<unsigned>(width), static_cast<unsigned>(height));
        const float scale = std::min({1.f, 1280.f / static_cast<float>(width),
                                      720.f / static_cast<float>(height)});
        const unsigned renderWidth = std::max(320u, static_cast<unsigned>(width * scale));
        const unsigned renderHeight = std::max(240u, static_cast<unsigned>(height * scale));
        setGuestResolution(renderWidth, renderHeight);
        setD3D9RenderSize(renderWidth, renderHeight);
    }
    {
        std::lock_guard<std::mutex> inputLock(instance.inputMutex);
        refreshGamepad(instance, guestDrivingControls());
    }
    setGuestPaused(false);
    startGuest(instance);
}

void surfaceChanged(void* opaque, ANativeWindow* window, int32_t width, int32_t height) {
    if (!opaque) return;
    auto& instance = *static_cast<CoreInstance*>(opaque);
    updateWindow(instance, window, width, height);
}

void surfaceDestroyed(void* opaque) {
    if (!opaque) return;
    auto& instance = *static_cast<CoreInstance*>(opaque);
    {
        std::lock_guard<std::mutex> lock(instance.stateMutex);
        if (instance.destroyed) return;
        instance.window = nullptr;
        instance.surfaceWidth = 0;
        instance.surfaceHeight = 0;
        instance.paused = true;
    }
    setGuestPaused(true);
    instance.clearInput();
    acknowledgeD3D9Surface(false);
    setD3D9HostWindow(nullptr);
}

void pausePlugin(void* opaque) {
    if (!opaque) return;
    auto& instance = *static_cast<CoreInstance*>(opaque);
    {
        std::lock_guard<std::mutex> lock(instance.stateMutex);
        if (instance.destroyed || instance.paused) return;
        instance.paused = true;
    }
    setGuestPaused(true);
    instance.clearInput();
    acknowledgeD3D9Surface(false);
    setD3D9HostWindow(nullptr);
}

void resumePlugin(void* opaque) {
    if (!opaque) return;
    auto& instance = *static_cast<CoreInstance*>(opaque);
    ANativeWindow* window = nullptr;
    int32_t width = 0, height = 0;
    {
        std::lock_guard<std::mutex> lock(instance.stateMutex);
        if (instance.destroyed) return;
        window = instance.window;
        width = instance.surfaceWidth;
        height = instance.surfaceHeight;
        instance.paused = window == nullptr;
    }
    if (!window) {
        setGuestPaused(true);
        return;
    }
    setD3D9HostWindow(window);
    acknowledgeD3D9Surface(true);
    if (width > 0 && height > 0) {
        setGuestDisplaySize(static_cast<unsigned>(width), static_cast<unsigned>(height));
        const float scale = std::min({1.f, 1280.f / static_cast<float>(width),
                                      720.f / static_cast<float>(height)});
        const unsigned renderWidth = std::max(320u, static_cast<unsigned>(width * scale));
        const unsigned renderHeight = std::max(240u, static_cast<unsigned>(height * scale));
        setD3D9RenderSize(renderWidth, renderHeight);
    }
    setGuestPaused(false);
}

void destroyPlugin(void* opaque) {
    if (!opaque) return;
    std::unique_ptr<CoreInstance> instance(static_cast<CoreInstance*>(opaque));
    {
        std::lock_guard<std::mutex> lock(instance->stateMutex);
        instance->destroyed = true;
        instance->paused = true;
        instance->window = nullptr;
    }
    setGuestPaused(true);
    instance->clearInput();
    acknowledgeD3D9Surface(false);
    setD3D9HostWindow(nullptr);
    requestGuestRuntimeStop();
    if (instance->guestThread.joinable()) instance->guestThread.join();
}

const char* lastError(void* opaque) {
    thread_local std::string result;
    if (!opaque) {
        result = g_create_error;
        return result.c_str();
    }
    const auto& instance = *static_cast<const CoreInstance*>(opaque);
    std::lock_guard<std::mutex> lock(instance.errorMutex);
    result = instance.error;
    return result.c_str();
}

const OAginCorePluginApiV1 kPluginApi = {
    OAGIN_CORE_HOST_ABI_V1,
    sizeof(OAginCorePluginApiV1),
    kEngineId,
    kDisplayName,
    createPlugin,
    surfaceCreated,
    surfaceChanged,
    surfaceDestroyed,
    handleInput,
    pausePlugin,
    resumePlugin,
    destroyPlugin,
    lastError
};

} // namespace

extern "C" __attribute__((visibility("default")))
const OAginCorePluginApiV1* oagin_core_query_v1(uint32_t requestedAbi) {
    return requestedAbi == OAGIN_CORE_HOST_ABI_V1 ? &kPluginApi : nullptr;
}
