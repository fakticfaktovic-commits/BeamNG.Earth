#pragma once

namespace realife {

struct TelemetrySample {
    // Local truck-frame acceleration in m/s^2.
    float longitudinal_accel = 0.0F; // + forward, - braking
    float lateral_accel = 0.0F;       // + right, - left
    float vertical_accel = 0.0F;
    // Local angular velocity in rad/s.
    float yaw_rate = 0.0F;
    float speed_mps = 0.0F;
    float engine_rpm = 0.0F;
};

struct MotionSettings {
    float overall_strength = 1.0F;
    float acceleration_pitch_deg_per_g = 1.15F;
    float corner_roll_deg_per_g = 1.8F;
    float corner_counter_yaw_deg_per_rad_s = 0.35F;
    float bump_pitch_deg_per_g = 0.12F;
    float bump_vertical_m_per_g = 0.0025F;
    float idle_vibration_deg = 0.035F;
    float smoothing_seconds = 0.18F;
    float max_pitch_deg = 2.5F;
    float max_roll_deg = 3.0F;
    float max_yaw_deg = 1.0F;
    float max_vertical_m = 0.008F;
    bool enabled = true;
};

struct CameraOffset {
    float yaw_deg = 0.0F;
    float pitch_deg = 0.0F;
    float roll_deg = 0.0F;
    float vertical_m = 0.0F;
};

class CameraMotion {
public:
    explicit CameraMotion(MotionSettings settings = {});
    void setSettings(const MotionSettings& settings);
    const MotionSettings& settings() const noexcept;
    CameraOffset update(const TelemetrySample& sample, float delta_seconds);
    void reset() noexcept;

private:
    struct Axis {
        float position = 0.0F;
        float velocity = 0.0F;
    };

    static float clamp(float value, float low, float high) noexcept;
    static float smoothStep(float value) noexcept;
    static void spring(Axis& axis, float target, float dt, float response_seconds) noexcept;

    MotionSettings settings_;
    Axis yaw_;
    Axis pitch_;
    Axis roll_;
    Axis vertical_;
    float vibration_phase_ = 0.0F;
};

} // namespace realife
