#ifndef OAGIN_CORE_PLUGIN_API_V1_H
#define OAGIN_CORE_PLUGIN_API_V1_H

/*
 * Stable native ABI between the OAgin APK and independently distributed Engine Cores.
 *
 * ABI rules:
 * - C linkage only. Do not expose C++ classes, STL containers, exceptions or compiler-owned types.
 * - All structs start with abi_version/struct_size so fields can be appended in a future ABI.
 * - Strings are UTF-8 and are borrowed for the duration documented by each callback.
 * - The host owns ANativeWindow references and keeps a valid window until surface_destroyed.
 * - A plugin must copy launch JSON and any host strings it needs after create() returns.
 * - The engine owns its render/audio threads and must stop them in destroy().
 */
#include <android/native_window.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OAGIN_CORE_HOST_ABI_V1 1u
#define OAGIN_CORE_PLUGIN_QUERY_SYMBOL_V1 "oagin_core_query_v1"

enum OAginCoreInputTypeV1 {
    OAGIN_CORE_INPUT_TOUCH = 1,
    OAGIN_CORE_INPUT_KEY = 2,
    OAGIN_CORE_INPUT_MOTION = 3
};

enum OAginCoreLifecycleV1 {
    OAGIN_CORE_LIFECYCLE_PAUSE = 1,
    OAGIN_CORE_LIFECYCLE_RESUME = 2
};

typedef struct OAginCoreHostServicesV1 {
    uint32_t abi_version;
    uint32_t struct_size;
    void* user_data;
    void (*log)(void* user_data, int32_t priority, const char* tag, const char* message);
    uint64_t (*monotonic_time_ms)(void* user_data);
} OAginCoreHostServicesV1;

typedef struct OAginCoreInputEventV1 {
    uint32_t struct_size;
    uint32_t type;
    int32_t action;
    int32_t source;
    int32_t pointer_id;
    int32_t key_code;
    int32_t scan_code;
    int32_t unicode_char;
    int32_t meta_state;
    int32_t repeat_count;
    int32_t buttons;
    float x;
    float y;
    float pressure;
    float axis_x;
    float axis_y;
    float axis_z;
    float axis_rz;
    float hat_x;
    float hat_y;
} OAginCoreInputEventV1;

typedef struct OAginCorePluginApiV1 {
    uint32_t abi_version;
    uint32_t struct_size;
    const char* engine_id;
    const char* display_name;

    /* Return 0 on success and store an opaque instance in out_instance. */
    int32_t (*create)(const OAginCoreHostServicesV1* host,
                      const char* launch_request_json,
                      void** out_instance);

    /* The host keeps the ANativeWindow valid until surface_destroyed(). */
    void (*surface_created)(void* instance, ANativeWindow* window);
    void (*surface_changed)(void* instance, ANativeWindow* window, int32_t width, int32_t height);
    void (*surface_destroyed)(void* instance);

    /* Called on the Android UI thread. Return nonzero when handled; queue work internally if needed.
     * The host uses this result for key and generic-motion fallback. Active touch gestures remain captured. */
    int32_t (*input)(void* instance, const OAginCoreInputEventV1* event);
    void (*pause)(void* instance);
    void (*resume)(void* instance);

    /* Must stop/join all plugin-owned threads and release engine resources. */
    void (*destroy)(void* instance);
    /* Optional. After create() fails, the host may call this with instance == NULL for a diagnostic. */
    const char* (*last_error)(void* instance);
} OAginCorePluginApiV1;

typedef const OAginCorePluginApiV1* (*OAginCoreQueryV1)(uint32_t requested_abi);

/*
 * Every Core plugin must export this exact symbol with default ELF visibility:
 *
 * extern "C" __attribute__((visibility("default")))
 * const OAginCorePluginApiV1* oagin_core_query_v1(uint32_t requested_abi);
 */
#ifdef __cplusplus
}
#endif

#endif /* OAGIN_CORE_PLUGIN_API_V1_H */
