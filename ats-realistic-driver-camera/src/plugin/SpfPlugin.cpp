#include "core/CameraMotion.hpp"

#include "SPF_Camera_API.h"
#include "SPF_Manifest_API.h"
#include "SPF_Plugin.h"
#include "SPF_Telemetry_API.h"
#include "SPF_TelemetryData.h"

#include <algorithm>
#include <chrono>
#include <cmath>

namespace {
constexpr float kRadToDeg = 57.29577951308232F;
constexpr float kDegToRad = 0.017453292519943295F;

const SPF_Core_API* g_core = nullptr;
SPF_Telemetry_Handle* g_telemetry = nullptr;
realife::CameraMotion g_motion;
std::chrono::steady_clock::time_point g_last_update{};
bool g_have_last_update = false;
bool g_have_applied_rotation = false;
float g_last_yaw_offset_rad = 0.0F;
float g_last_pitch_offset_rad = 0.0F;
float g_last_roll_offset_deg = 0.0F;

float wrapYaw(float value) {
    constexpr float pi = 3.14159265358979323846F;
    constexpr float twoPi = 2.0F * pi;
    while (value > pi) value -= twoPi;
    while (value < -pi) value += twoPi;
    return value;
}

void restoreCameraOffsets() {
    if (!g_core || !g_core->camera || !g_have_applied_rotation) return;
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
    g_last_yaw_offset_rad = 0.0F;
    g_last_pitch_offset_rad = 0.0F;
    g_last_roll_offset_deg = 0.0F;
    g_have_applied_rotation = false;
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
    if (g_have_last_update) {
        dt = std::chrono::duration<float>(now - g_last_update).count();
    }
    g_last_update = now;
    g_have_last_update = true;

    // SCS local axes: X=right, Y=up, Z=forward. SPF reports m/s² and rad/s.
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
            // Remove our previous frame's offset before adding the new one. Any mouse
            // movement since then remains in the base rotation and is never overwritten.
            const float base_yaw = wrapYaw(yaw - g_last_yaw_offset_rad);
            const float base_pitch = pitch - g_last_pitch_offset_rad;
            g_last_yaw_offset_rad = offset.yaw_deg * kDegToRad;
            g_last_pitch_offset_rad = offset.pitch_deg * kDegToRad;
            camera->Cam_SetInteriorHeadRot(wrapYaw(base_yaw + g_last_yaw_offset_rad),
                                           base_pitch + g_last_pitch_offset_rad);
            g_have_applied_rotation = true;
        }
    }
    if (camera->Cam_GetInteriorRollOffset && camera->Cam_SetInteriorRollOffset) {
        float current_roll = 0.0F;
        if (camera->Cam_GetInteriorRollOffset(&current_roll)) {
            const float base_roll = current_roll - g_last_roll_offset_deg;
            g_last_roll_offset_deg = offset.roll_deg;
            camera->Cam_SetInteriorRollOffset(base_roll + g_last_roll_offset_deg);
            g_have_applied_rotation = true;
        }
    }
}

void onLoad(const SPF_Load_API*) {}

void onActivated(const SPF_Core_API* api) {
    g_core = api;
    if (!g_core || !g_core->telemetry || !g_core->telemetry->Tel_GetContext) return;
    g_telemetry = g_core->telemetry->Tel_GetContext("ATSRealisticDriverCamera");
    g_last_update = std::chrono::steady_clock::now();
    g_have_last_update = false;
}

void onUnload() {
    restoreCameraOffsets();
    g_motion.reset();
    g_telemetry = nullptr;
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
    if (api->Info_SetName) api->Info_SetName(handle, "ATS Realistic Driver Camera");
    if (api->Info_SetVersion) api->Info_SetVersion(handle, "0.2.0");
    if (api->Info_SetAuthor) api->Info_SetAuthor(handle, "ATS Realistic Driver Camera contributors");
    if (api->Info_SetDescriptionLiteral)
        api->Info_SetDescriptionLiteral(handle,
            "Subtle physics-driven interior camera motion. No webcam or external tracker required.");
    if (api->Policy_SetAllowUserConfig) api->Policy_SetAllowUserConfig(handle, true);
}
} // namespace

extern "C" SPF_PLUGIN_EXPORT bool SPF_GetPlugin(SPF_Plugin_Exports* exports) {
    if (!exports) return false;
    *exports = {};
    exports->OnLoad = onLoad;
    exports->OnUnload = onUnload;
    exports->OnUpdate = updateCamera;
    exports->OnActivated = onActivated;
    exports->OnWorldUnloaded = onWorldUnloaded;
    return true;
}

extern "C" SPF_PLUGIN_EXPORT bool SPF_GetManifestAPI(SPF_Manifest_API* out_api) {
    if (!out_api) return false;
    out_api->BuildManifest = buildManifest;
    return true;
}
