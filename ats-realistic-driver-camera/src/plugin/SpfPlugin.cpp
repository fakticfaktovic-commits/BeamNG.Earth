#include "core/CameraMotion.hpp"

#include "SPF_Camera_API.h"
#include "SPF_Config_API.h"
#include "SPF_Manifest_API.h"
#include "SPF_Plugin.h"
#include "SPF_Telemetry_API.h"
#include "SPF_TelemetryData.h"

#include <algorithm>
#include <chrono>
#include <cmath>

namespace {
constexpr float kDegToRad = 0.017453292519943295F;
constexpr const char* kPluginName = "ATS Realistic Driver Camera";

const SPF_Core_API* g_core = nullptr;
SPF_Config_API* g_config_api = nullptr;
SPF_Config_Handle* g_config = nullptr;
SPF_Telemetry_Handle* g_telemetry = nullptr;
realife::CameraMotion g_motion;
std::chrono::steady_clock::time_point g_last_update{};
bool g_have_last_update = false;
bool g_have_applied_camera_offset = false;
float g_last_yaw_offset_rad = 0.0F;
float g_last_pitch_offset_rad = 0.0F;
float g_last_roll_offset_deg = 0.0F;
float g_last_vertical_offset_m = 0.0F;

float clampSetting(double value, float low, float high, float fallback) {
    if (!std::isfinite(value)) return fallback;
    return std::clamp(static_cast<float>(value), low, high);
}

void loadSettings() {
    if (!g_config_api || !g_config) return;
    realife::MotionSettings settings;
    if (g_config_api->Cfg_GetBool)
        settings.enabled = g_config_api->Cfg_GetBool(g_config, "settings.enabled", settings.enabled);
    if (g_config_api->Cfg_GetFloat) {
        settings.overall_strength = clampSetting(g_config_api->Cfg_GetFloat(
            g_config, "settings.overall_strength", settings.overall_strength), 0.0F, 2.0F, 1.0F);
        settings.acceleration_pitch_deg_per_g = clampSetting(g_config_api->Cfg_GetFloat(
            g_config, "settings.acceleration_pitch", settings.acceleration_pitch_deg_per_g), 0.0F, 4.0F, 1.15F);
        settings.corner_roll_deg_per_g = clampSetting(g_config_api->Cfg_GetFloat(
            g_config, "settings.corner_roll", settings.corner_roll_deg_per_g), 0.0F, 5.0F, 1.8F);
        settings.corner_counter_yaw_deg_per_rad_s = clampSetting(g_config_api->Cfg_GetFloat(
            g_config, "settings.corner_yaw", settings.corner_counter_yaw_deg_per_rad_s), 0.0F, 1.5F, 0.35F);
        settings.smoothing_seconds = clampSetting(g_config_api->Cfg_GetFloat(
            g_config, "settings.smoothing", settings.smoothing_seconds), 0.05F, 0.8F, 0.18F);
        settings.idle_vibration_deg = clampSetting(g_config_api->Cfg_GetFloat(
            g_config, "settings.engine_vibration", settings.idle_vibration_deg), 0.0F, 0.15F, 0.035F);
    }
    g_motion.setSettings(settings);
}

float wrapYaw(float value) {
    constexpr float pi = 3.14159265358979323846F;
    constexpr float twoPi = 2.0F * pi;
    while (value > pi) value -= twoPi;
    while (value < -pi) value += twoPi;
    return value;
}

void restoreCameraOffsets() {
    if (!g_core || !g_core->camera || !g_have_applied_camera_offset) return;
    auto* camera = g_core->camera;
    if (camera->Cam_GetInteriorHeadRot && camera->Cam_SetInteriorHeadRot) {
        float yaw = 0.0F, pitch = 0.0F;
        if (camera->Cam_GetInteriorHeadRot(&yaw, &pitch)) {
            camera->Cam_SetInteriorHeadRot(wrapYaw(yaw - g_last_yaw_offset_rad),
                                           pitch - g_last_pitch_offset_rad);
        }
    }
    if (camera->Cam_GetInteriorRollOffset && camera->Cam_SetInteriorRollOffset) {
        float roll = 0.0F;
        if (camera->Cam_GetInteriorRollOffset(&roll))
            camera->Cam_SetInteriorRollOffset(roll - g_last_roll_offset_deg);
    }
    if (camera->Cam_GetInteriorSeatPos && camera->Cam_SetInteriorSeatPos) {
        float x = 0.0F, y = 0.0F, z = 0.0F;
        if (camera->Cam_GetInteriorSeatPos(&x, &y, &z))
            camera->Cam_SetInteriorSeatPos(x, y - g_last_vertical_offset_m, z);
    }
    g_last_yaw_offset_rad = 0.0F;
    g_last_pitch_offset_rad = 0.0F;
    g_last_roll_offset_deg = 0.0F;
    g_last_vertical_offset_m = 0.0F;
    g_have_applied_camera_offset = false;
}

void updateCamera() {
    if (!g_core || !g_core->telemetry || !g_core->camera ||
        !g_telemetry || !g_core->telemetry->Tel_GetTruckData) return;

    SPF_CameraType camera_type = SPF_CAMERA_DEVELOPER_FREE;
    if (!g_core->camera->Cam_GetCurrentCamera ||
        !g_core->camera->Cam_GetCurrentCamera(&camera_type) ||
        camera_type != SPF_CAMERA_INTERIOR) {
        restoreCameraOffsets();
        g_motion.reset();
        g_have_last_update = false;
        return;
    }

    SPF_TruckData truck{};
    g_core->telemetry->Tel_GetTruckData(g_telemetry, &truck, sizeof(truck));

    const auto now = std::chrono::steady_clock::now();
    float dt = 1.0F / 60.0F;
    if (g_have_last_update) dt = std::chrono::duration<float>(now - g_last_update).count();
    g_last_update = now;
    g_have_last_update = true;

    // SPF reports local truck-frame acceleration in m/s² and angular velocity in rad/s.
    // Axis/sign conventions are intentionally documented for in-game verification.
    realife::TelemetrySample sample;
    sample.longitudinal_accel = truck.local_linear_acceleration.z;
    sample.lateral_accel = truck.local_linear_acceleration.x;
    sample.vertical_accel = truck.local_linear_acceleration.y;
    sample.yaw_rate = truck.local_angular_velocity.y;
    sample.speed_mps = std::abs(truck.speed);
    sample.engine_rpm = truck.engine_rpm;
    const auto offset = g_motion.update(sample, dt);

    auto* camera = g_core->camera;
    if (camera->Cam_GetInteriorHeadRot && camera->Cam_SetInteriorHeadRot) {
        float yaw = 0.0F, pitch = 0.0F;
        if (camera->Cam_GetInteriorHeadRot(&yaw, &pitch)) {
            // Remove our last frame's offset, leaving any intervening mouse-look delta intact.
            const float base_yaw = wrapYaw(yaw - g_last_yaw_offset_rad);
            const float base_pitch = pitch - g_last_pitch_offset_rad;
            g_last_yaw_offset_rad = offset.yaw_deg * kDegToRad;
            g_last_pitch_offset_rad = offset.pitch_deg * kDegToRad;
            camera->Cam_SetInteriorHeadRot(wrapYaw(base_yaw + g_last_yaw_offset_rad),
                                           base_pitch + g_last_pitch_offset_rad);
            g_have_applied_camera_offset = true;
        }
    }
    if (camera->Cam_GetInteriorRollOffset && camera->Cam_SetInteriorRollOffset) {
        float current_roll = 0.0F;
        if (camera->Cam_GetInteriorRollOffset(&current_roll)) {
            const float base_roll = current_roll - g_last_roll_offset_deg;
            g_last_roll_offset_deg = offset.roll_deg;
            camera->Cam_SetInteriorRollOffset(base_roll + g_last_roll_offset_deg);
            g_have_applied_camera_offset = true;
        }
    }
    if (camera->Cam_GetInteriorSeatPos && camera->Cam_SetInteriorSeatPos) {
        float x = 0.0F, y = 0.0F, z = 0.0F;
        if (camera->Cam_GetInteriorSeatPos(&x, &y, &z)) {
            const float base_y = y - g_last_vertical_offset_m;
            g_last_vertical_offset_m = offset.vertical_m;
            camera->Cam_SetInteriorSeatPos(x, base_y + g_last_vertical_offset_m, z);
            g_have_applied_camera_offset = true;
        }
    }
}

void onLoad(const SPF_Load_API* load_api) {
    if (!load_api || !load_api->config) return;
    g_config_api = load_api->config;
    if (g_config_api->Cfg_GetContext)
        g_config = g_config_api->Cfg_GetContext(kPluginName);
    loadSettings();
}

void onActivated(const SPF_Core_API* api) {
    g_core = api;
    if (!g_core) return;
    if (!g_config_api) g_config_api = g_core->config;
    if (!g_config && g_config_api && g_config_api->Cfg_GetContext)
        g_config = g_config_api->Cfg_GetContext(kPluginName);
    loadSettings();
    if (!g_core->telemetry || !g_core->telemetry->Tel_GetContext) return;
    g_telemetry = g_core->telemetry->Tel_GetContext(kPluginName);
    g_last_update = std::chrono::steady_clock::now();
    g_have_last_update = false;
}

void onSettingChanged(SPF_Config_Handle* config_handle, const char*) {
    if (config_handle) g_config = config_handle;
    loadSettings();
}

void onUnload() {
    restoreCameraOffsets();
    g_motion.reset();
    g_telemetry = nullptr;
    g_config = nullptr;
    g_config_api = nullptr;
    g_core = nullptr;
    g_have_last_update = false;
}

void onWorldUnloaded() {
    restoreCameraOffsets();
    g_motion.reset();
    g_have_last_update = false;
}

void buildManifest(SPF_Manifest_Builder_Handle* handle,
                   const SPF_Manifest_Builder_API* api) {
    if (!handle || !api) return;
    if (api->Info_SetName) api->Info_SetName(handle, kPluginName);
    if (api->Info_SetVersion) api->Info_SetVersion(handle, "0.3.0");
    if (api->Info_SetAuthor) api->Info_SetAuthor(handle, "ATS Realistic Driver Camera contributors");
    if (api->Info_SetDescriptionLiteral)
        api->Info_SetDescriptionLiteral(handle,
            "Subtle physics-driven interior camera motion. No webcam or external tracker required.");
    if (api->Policy_SetAllowUserConfig) api->Policy_SetAllowUserConfig(handle, true);
    if (api->Policy_AddConfigurableSystem) api->Policy_AddConfigurableSystem(handle, "settings");
    if (api->Settings_SetJson) {
        api->Settings_SetJson(handle, R"json({
            "enabled": true,
            "overall_strength": 1.0,
            "acceleration_pitch": 1.15,
            "corner_roll": 1.8,
            "corner_yaw": 0.35,
            "smoothing": 0.18,
            "engine_vibration": 0.035
        })json");
    }
}
} // namespace

extern "C" SPF_PLUGIN_EXPORT bool SPF_GetPlugin(SPF_Plugin_Exports* exports) {
    if (!exports) return false;
    *exports = {};
    exports->OnLoad = onLoad;
    exports->OnUnload = onUnload;
    exports->OnUpdate = updateCamera;
    exports->OnActivated = onActivated;
    exports->OnSettingChanged = onSettingChanged;
    exports->OnWorldUnloaded = onWorldUnloaded;
    return true;
}

extern "C" SPF_PLUGIN_EXPORT bool SPF_GetManifestAPI(SPF_Manifest_API* out_api) {
    if (!out_api) return false;
    out_api->BuildManifest = buildManifest;
    return true;
}
