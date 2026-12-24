#include <oagin/core_plugin_api_v1.h>
#include <cstdint>
namespace {
constexpr std::int32_t kRuntimeNotReady = -1001;
constexpr char kNotReadyError[] =
    "Star Wars: Shadows of the Empire PC runtime is not implemented yet; "
    "this development plugin is not a playable Core and must not be released.";
int32_t create_instance(const OAginCoreHostServicesV1*, const char*, void** out_instance) {
    if (out_instance != nullptr) *out_instance = nullptr;
    return kRuntimeNotReady;
}
void surface_created(void*, ANativeWindow*) {}
void surface_changed(void*, ANativeWindow*, int32_t, int32_t) {}
void surface_destroyed(void*) {}
int32_t input(void*, const OAginCoreInputEventV1*) { return 0; }
void pause(void*) {}
void resume(void*) {}
void destroy(void*) {}
const char* last_error(void*) { return kNotReadyError; }
const OAginCorePluginApiV1 kApi = {
    OAGIN_CORE_HOST_ABI_V1, sizeof(OAginCorePluginApiV1),
    "star-wars-shadows", "Star Wars: Shadows of the Empire (PC)",
    &create_instance, &surface_created, &surface_changed, &surface_destroyed,
    &input, &pause, &resume, &destroy, &last_error
};
}  // namespace
extern "C" __attribute__((visibility("default")))
const OAginCorePluginApiV1* oagin_core_query_v1(uint32_t requested_abi) {
    return requested_abi == OAGIN_CORE_HOST_ABI_V1 ? &kApi : nullptr;
}
