#include <oagin/core_plugin_api_v1.h>

#include "sote/game_data_inspector.hpp"
#include "sote/launch_request.hpp"

#include <android/log.h>

#include <cerrno>
#include <cstdint>
#include <string>

namespace {

thread_local std::string g_last_error;

void log_message(const OAginCoreHostServicesV1* host, int32_t priority,
                 const char* message) {
    if (host != nullptr && host->log != nullptr) {
        host->log(host->user_data, priority, "ShadowsPC", message);
    } else {
        __android_log_print(static_cast<android_LogPriority>(priority), "ShadowsPC", "%s", message);
    }
}

int32_t create_instance(const OAginCoreHostServicesV1* host,
                        const char* launch_request_json,
                        void** out_instance) {
    if (out_instance == nullptr) {
        g_last_error = "The OAgin host did not provide an instance output pointer.";
        return -EINVAL;
    }
    *out_instance = nullptr;
    g_last_error.clear();

    if (host == nullptr ||
        host->abi_version != OAGIN_CORE_HOST_ABI_V1 ||
        host->struct_size < static_cast<std::uint32_t>(sizeof(OAginCoreHostServicesV1)) ||
        launch_request_json == nullptr) {
        g_last_error = "The OAgin Core Host ABI v1 request is incomplete or incompatible.";
        log_message(host, ANDROID_LOG_ERROR, g_last_error.c_str());
        return -EINVAL;
    }

    std::string engine_id;
    std::string game_id;
    std::string game_directory;
    std::string parse_error;
    if (!sote::extract_json_string_member(
            launch_request_json, "engineId", engine_id, parse_error) ||
        !sote::extract_json_string_member(
            launch_request_json, "gameId", game_id, parse_error) ||
        !sote::extract_json_string_member(
            launch_request_json, "gameDirectory", game_directory, parse_error)) {
        g_last_error = "Invalid OAgin launch request: " + parse_error;
        log_message(host, ANDROID_LOG_ERROR, g_last_error.c_str());
        return -EINVAL;
    }
    if (engine_id != "star-wars-shadows" ||
        game_id != "shadows-of-the-empire-pc") {
        g_last_error = "The launch request does not target the Star Wars: Shadows of the Empire PC Core.";
        log_message(host, ANDROID_LOG_ERROR, g_last_error.c_str());
        return -EINVAL;
    }

    const auto inspection = sote::inspect_game_data(game_directory);
    if (!inspection.valid) {
        g_last_error = "Shadows PC game-data validation failed.";
        if (!inspection.issues.empty()) {
            g_last_error += " " + inspection.issues.front();
        }
        log_message(host, ANDROID_LOG_ERROR, g_last_error.c_str());
        return -EINVAL;
    }

    // Fail closed until the measured DATAxx resource decoder, game loop and
    // renderer are implemented. A blank window must never be reported as a
    // playable port.
    g_last_error =
        "The PC 1.1 data layout passed the initial read-only inspection, but "
        "the native gameplay runtime is not implemented yet; launch was refused.";
    log_message(host, ANDROID_LOG_WARN, g_last_error.c_str());
    return -ENOTSUP;
}

void surface_created(void*, ANativeWindow*) {}
void surface_changed(void*, ANativeWindow*, int32_t, int32_t) {}
void surface_destroyed(void*) {}
int32_t input_event(void*, const OAginCoreInputEventV1*) { return 0; }
void pause_instance(void*) {}
void resume_instance(void*) {}
void destroy_instance(void*) {}
const char* last_error(void*) { return g_last_error.c_str(); }

const OAginCorePluginApiV1 kPluginApi = {
    OAGIN_CORE_HOST_ABI_V1,
    static_cast<uint32_t>(sizeof(OAginCorePluginApiV1)),
    "star-wars-shadows",
    "Star Wars: Shadows of the Empire (PC)",
    &create_instance,
    &surface_created,
    &surface_changed,
    &surface_destroyed,
    &input_event,
    &pause_instance,
    &resume_instance,
    &destroy_instance,
    &last_error
};

}  // namespace

extern "C" __attribute__((visibility("default")))
const OAginCorePluginApiV1* oagin_core_query_v1(uint32_t requested_abi) {
    return requested_abi == OAGIN_CORE_HOST_ABI_V1 ? &kPluginApi : nullptr;
}
