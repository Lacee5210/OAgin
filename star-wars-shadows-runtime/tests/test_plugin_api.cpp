#include <oagin/core_plugin_api_v1.h>
#include <cstdint>
#include <cassert>
#include <cstring>
extern "C" const OAginCorePluginApiV1* oagin_core_query_v1(std::uint32_t requested_abi);
int main() {
    assert(oagin_core_query_v1(0) == nullptr);
    const auto* api = oagin_core_query_v1(OAGIN_CORE_HOST_ABI_V1);
    assert(api != nullptr);
    assert(api->abi_version == OAGIN_CORE_HOST_ABI_V1);
    assert(api->struct_size == sizeof(OAginCorePluginApiV1));
    assert(std::strcmp(api->engine_id, "star-wars-shadows") == 0);
    assert(api->create != nullptr && api->destroy != nullptr);
    assert(api->surface_created != nullptr && api->surface_changed != nullptr);
    assert(api->surface_destroyed != nullptr && api->input != nullptr);
    assert(api->pause != nullptr && api->resume != nullptr && api->last_error != nullptr);
    OAginCoreHostServicesV1 host{};
    host.abi_version = OAGIN_CORE_HOST_ABI_V1;
    host.struct_size = sizeof(host);
    void* instance = reinterpret_cast<void*>(static_cast<std::uintptr_t>(1));
    const int32_t result = api->create(&host, "{}", &instance);
    assert(result != 0 && instance == nullptr);
    assert(std::strstr(api->last_error(nullptr), "not implemented") != nullptr);
    return 0;
}
