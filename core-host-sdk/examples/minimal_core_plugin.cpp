#include <oagin/core_plugin_api_v1.h>
#include <android/log.h>
#include <cstdlib>

namespace {
struct Instance {
    bool paused = false;
};

int32_t create(const OAginCoreHostServicesV1* host, const char* launch_json, void** out) {
    if (!host || host->abi_version != OAGIN_CORE_HOST_ABI_V1 || !launch_json || !out) return -1;
    auto* instance = new Instance();
    *out = instance;
    if (host->log) host->log(host->user_data, ANDROID_LOG_INFO, "ExampleCore", "Core Host ABI v1 instance created");
    return 0;
}
void surface_created(void*, ANativeWindow*) {}
void surface_changed(void*, ANativeWindow*, int32_t, int32_t) {}
void surface_destroyed(void*) {}
int32_t input(void*, const OAginCoreInputEventV1*) { return 0; }
void pause(void* value) { if (value) static_cast<Instance*>(value)->paused = true; }
void resume(void* value) { if (value) static_cast<Instance*>(value)->paused = false; }
void destroy(void* value) { delete static_cast<Instance*>(value); }
const char* last_error(void*) { return "No error"; }

const OAginCorePluginApiV1 API = {
    OAGIN_CORE_HOST_ABI_V1,
    sizeof(OAginCorePluginApiV1),
    "example",
    "Example Engine",
    &create,
    &surface_created,
    &surface_changed,
    &surface_destroyed,
    &input,
    &pause,
    &resume,
    &destroy,
    &last_error
};
}

extern "C" __attribute__((visibility("default")))
const OAginCorePluginApiV1* oagin_core_query_v1(uint32_t requested_abi) {
    return requested_abi == OAGIN_CORE_HOST_ABI_V1 ? &API : nullptr;
}
