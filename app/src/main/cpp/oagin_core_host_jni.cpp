#include <jni.h>
#include <android/native_window_jni.h>
#include <android/log.h>
#include <time.h>
#include <dlfcn.h>
#include <cerrno>
#include <unistd.h>
#include <oagin/core_plugin_api_v1.h>

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>

namespace {
struct PluginHandle {
    void* library = nullptr;
    const OAginCorePluginApiV1* api = nullptr;
    std::string engine_id;
    std::string library_path;
    std::string last_error;
};

struct PluginInstance {
    std::shared_ptr<PluginHandle> plugin;
    void* opaque = nullptr;
    ANativeWindow* window = nullptr;
};

std::mutex g_mutex;
std::unordered_map<jlong, std::shared_ptr<PluginHandle>> g_plugins;
std::unordered_map<jlong, std::shared_ptr<PluginInstance>> g_instances;
std::unordered_map<std::string, jlong> g_plugin_by_engine;
std::atomic<jlong> g_next_handle{1};
std::string g_last_error;

void set_error(const std::string& value) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_last_error = value;
}

std::string from_java(JNIEnv* env, jstring value) {
    if (!value) return {};
    const char* chars = env->GetStringUTFChars(value, nullptr);
    if (!chars) return {};
    std::string result(chars);
    env->ReleaseStringUTFChars(value, chars);
    return result;
}

void host_log(void*, int32_t priority, const char* tag, const char* message) {
    int android_priority = priority;
    if (android_priority < ANDROID_LOG_UNKNOWN || android_priority > ANDROID_LOG_SILENT) {
        android_priority = ANDROID_LOG_INFO;
    }
    __android_log_write(android_priority,
                        (tag && tag[0]) ? tag : "OAgin.Core",
                        (message && message[0]) ? message : "");
}

uint64_t host_monotonic_time_ms(void*) {
    timespec value{};
    if (clock_gettime(CLOCK_MONOTONIC, &value) != 0) return 0;
    return static_cast<uint64_t>(value.tv_sec) * 1000ULL
            + static_cast<uint64_t>(value.tv_nsec / 1000000ULL);
}

const OAginCoreHostServicesV1 HOST_SERVICES = {
    OAGIN_CORE_HOST_ABI_V1,
    sizeof(OAginCoreHostServicesV1),
    nullptr,
    &host_log,
    &host_monotonic_time_ms
};

std::shared_ptr<PluginHandle> find_plugin(jlong handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    const auto found = g_plugins.find(handle);
    return found == g_plugins.end() ? nullptr : found->second;
}

std::shared_ptr<PluginInstance> find_instance(jlong handle, jlong instance_handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    const auto found = g_instances.find(instance_handle);
    if (found == g_instances.end() || !found->second || !found->second->plugin) return nullptr;
    if (handle != 0) {
        const auto plugin = g_plugins.find(handle);
        if (plugin == g_plugins.end() || found->second->plugin != plugin->second) return nullptr;
    }
    return found->second;
}

jstring to_java(JNIEnv* env, const std::string& value) {
    return env->NewStringUTF(value.c_str());
}
}

extern "C" JNIEXPORT jlong JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeLoad(
        JNIEnv* env, jclass, jstring library_path, jstring expected_engine_id) {
    const std::string path = from_java(env, library_path);
    const std::string expected_id = from_java(env, expected_engine_id);
    if (path.empty() || expected_id.empty()) {
        set_error("Core plugin path or engine ID is empty.");
        return 0;
    }

    {
        std::lock_guard<std::mutex> lock(g_mutex);
        const auto existing = g_plugin_by_engine.find(expected_id);
        if (existing != g_plugin_by_engine.end()) {
            const auto loaded = g_plugins.find(existing->second);
            if (loaded != g_plugins.end() && loaded->second) {
                if (loaded->second->library && loaded->second->library_path == path) return existing->second;
                g_last_error = "This engine already has a native Core loaded in this process. Restart OAgin to switch versions.";
                return 0;
            }
        }
    }

    void* library = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
    if (!library) {
        const char* linker_error = dlerror();
        set_error(std::string("dlopen failed for Core entrypoint: ")
                + (linker_error ? linker_error : "unknown linker error"));
        return 0;
    }

    dlerror();
    auto query = reinterpret_cast<OAginCoreQueryV1>(dlsym(library, OAGIN_CORE_PLUGIN_QUERY_SYMBOL_V1));
    const char* symbol_error = dlerror();
    if (!query || symbol_error) {
        std::string message = "Core entrypoint does not export oagin_core_query_v1.";
        if (symbol_error) message += std::string(" ") + symbol_error;
        dlclose(library);
        set_error(message);
        return 0;
    }

    const OAginCorePluginApiV1* api = query(OAGIN_CORE_HOST_ABI_V1);
    if (!api || api->abi_version != OAGIN_CORE_HOST_ABI_V1
            || api->struct_size < sizeof(OAginCorePluginApiV1)
            || !api->engine_id || !api->display_name || !api->display_name[0]
            || expected_id != api->engine_id
            || !api->create || !api->surface_created || !api->surface_changed
            || !api->surface_destroyed || !api->input || !api->pause
            || !api->resume || !api->destroy) {
        dlclose(library);
        set_error("Core plugin does not implement the complete OAgin Core Host ABI v1 contract.");
        return 0;
    }

    auto plugin = std::make_shared<PluginHandle>();
    plugin->library = library;
    plugin->api = api;
    plugin->engine_id = expected_id;
    plugin->library_path = path;
    const jlong handle = g_next_handle.fetch_add(1);

    {
        std::lock_guard<std::mutex> lock(g_mutex);
        g_plugins.emplace(handle, plugin);
        g_plugin_by_engine[expected_id] = handle;
        g_last_error.clear();
    }
    __android_log_print(ANDROID_LOG_INFO, "OAgin.Core",
                        "Loaded Core Host ABI v1 plugin engine=%s", expected_id.c_str());
    return handle;
}

extern "C" JNIEXPORT jlong JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeCreate(
        JNIEnv* env, jclass, jlong plugin_handle, jstring launch_request_json) {
    auto plugin = find_plugin(plugin_handle);
    if (!plugin || !plugin->api) {
        set_error("Core plugin handle is invalid.");
        return 0;
    }
    const std::string request = from_java(env, launch_request_json);
    if (request.empty()) {
        set_error("Core launch request is empty.");
        return 0;
    }

    auto instance = std::make_shared<PluginInstance>();
    instance->plugin = plugin;
    const int32_t result = plugin->api->create(&HOST_SERVICES, request.c_str(), &instance->opaque);
    if (result != 0 || !instance->opaque) {
        std::string message = "Core plugin create() failed.";
        // A failed create() may leave out_instance null. Never call a plugin's
        // last_error() with a null handle unless it explicitly opted into that contract.
        if (instance->opaque && plugin->api->last_error) {
            const char* detail = plugin->api->last_error(instance->opaque);
            if (detail && detail[0]) message += std::string(" ") + detail;
        }
        if (instance->opaque) plugin->api->destroy(instance->opaque);
        plugin->last_error = message;
        set_error(message);
        return 0;
    }
    const jlong handle = g_next_handle.fetch_add(1);
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        g_instances.emplace(handle, instance);
        g_last_error.clear();
    }
    return handle;
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeSurfaceCreated(
        JNIEnv* env, jclass, jlong plugin_handle, jlong instance_handle, jobject surface) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (!instance || !surface) return;
    ANativeWindow* window = ANativeWindow_fromSurface(env, surface);
    if (!window) {
        set_error("Android did not provide an ANativeWindow for the Core surface.");
        return;
    }
    if (instance->window) {
        instance->plugin->api->surface_destroyed(instance->opaque);
        ANativeWindow_release(instance->window);
    }
    instance->window = window;
    instance->plugin->api->surface_created(instance->opaque, window);
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeSurfaceChanged(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle, jint width, jint height) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (instance && instance->window) {
        instance->plugin->api->surface_changed(instance->opaque, instance->window, width, height);
    }
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeSurfaceDestroyed(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (!instance || !instance->window) return;
    instance->plugin->api->surface_destroyed(instance->opaque);
    ANativeWindow_release(instance->window);
    instance->window = nullptr;
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeTouch(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle, jint action,
        jint pointer_id, jfloat x, jfloat y, jfloat pressure, jint source) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (!instance) return;
    OAginCoreInputEventV1 event{};
    event.struct_size = sizeof(event);
    event.type = OAGIN_CORE_INPUT_TOUCH;
    event.action = action;
    event.source = source;
    event.pointer_id = pointer_id;
    event.x = x;
    event.y = y;
    event.pressure = pressure;
    instance->plugin->api->input(instance->opaque, &event);
}

extern "C" JNIEXPORT jboolean JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeKey(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle, jint action,
        jint source, jint key_code, jint scan_code, jint unicode_char,
        jint meta_state, jint repeat_count) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (!instance) return JNI_FALSE;
    OAginCoreInputEventV1 event{};
    event.struct_size = sizeof(event);
    event.type = OAGIN_CORE_INPUT_KEY;
    event.action = action;
    event.source = source;
    event.key_code = key_code;
    event.scan_code = scan_code;
    event.unicode_char = unicode_char;
    event.meta_state = meta_state;
    event.repeat_count = repeat_count;
    return instance->plugin->api->input(instance->opaque, &event) != 0 ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT jboolean JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeMotion(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle, jint action,
        jint source, jfloat x, jfloat y, jfloat axis_x, jfloat axis_y,
        jfloat axis_z, jfloat axis_rz, jfloat hat_x, jfloat hat_y, jint buttons) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (!instance) return JNI_FALSE;
    OAginCoreInputEventV1 event{};
    event.struct_size = sizeof(event);
    event.type = OAGIN_CORE_INPUT_MOTION;
    event.action = action;
    event.source = source;
    event.x = x;
    event.y = y;
    event.axis_x = axis_x;
    event.axis_y = axis_y;
    event.axis_z = axis_z;
    event.axis_rz = axis_rz;
    event.hat_x = hat_x;
    event.hat_y = hat_y;
    event.buttons = buttons;
    return instance->plugin->api->input(instance->opaque, &event) != 0 ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativePause(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (instance) instance->plugin->api->pause(instance->opaque);
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeResume(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (instance) instance->plugin->api->resume(instance->opaque);
}

extern "C" JNIEXPORT jstring JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeLastError(
        JNIEnv* env, jclass, jlong plugin_handle, jlong instance_handle) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (instance && instance->plugin->api->last_error) {
        const char* detail = instance->plugin->api->last_error(instance->opaque);
        if (detail && detail[0]) return to_java(env, detail);
    }
    auto plugin = find_plugin(plugin_handle);
    if (plugin && !plugin->last_error.empty()) return to_java(env, plugin->last_error);
    std::lock_guard<std::mutex> lock(g_mutex);
    return to_java(env, g_last_error.empty() ? std::string("Unknown Core Host error.") : g_last_error);
}

extern "C" JNIEXPORT void JNICALL
Java_com_oagin_app_cores_CorePluginNativeBridge_nativeDestroy(
        JNIEnv*, jclass, jlong plugin_handle, jlong instance_handle) {
    auto instance = find_instance(plugin_handle, instance_handle);
    if (!instance) return;
    if (instance->window) {
        instance->plugin->api->surface_destroyed(instance->opaque);
        ANativeWindow_release(instance->window);
        instance->window = nullptr;
    }
    instance->plugin->api->destroy(instance->opaque);
    std::lock_guard<std::mutex> lock(g_mutex);
    g_instances.erase(instance_handle);
}

// Small APK-owned POSIX bridge used by the legacy Quake 4 SDL Activity.
// Keep this in the existing Core Host library so no extra shared object or Engine Core
// inventory entry is needed. The working-directory change is process-local.
extern "C" JNIEXPORT jint JNICALL
Java_com_oagin_quake4_Quake4Activity_nativeChdir(
        JNIEnv* env, jclass, jstring path_value) {
    if (path_value == nullptr) return EINVAL;
    const char* path = env->GetStringUTFChars(path_value, nullptr);
    if (path == nullptr) return ENOMEM;
    const int result = ::chdir(path);
    const int error_number = result == 0 ? 0 : errno;
    env->ReleaseStringUTFChars(path_value, path);
    return error_number;
}

extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM*, void*) {
    return JNI_VERSION_1_6;
}
