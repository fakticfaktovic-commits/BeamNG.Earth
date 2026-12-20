#include "core/CameraMotion.hpp"

#include <algorithm>
#include <cmath>

namespace realife {
namespace {
constexpr float kGravity = 9.80665F;
constexpr float kPi = 3.14159265358979323846F;
constexpr float kRadToDeg = 180.0F / kPi;
constexpr float kMaxDeltaSeconds = 0.05F;
}

CameraMotion::CameraMotion(MotionSettings settings) : settings_(settings) {}

void CameraMotion::setSettings(const MotionSettings& settings) {
    settings_ = settings;
}

const MotionSettings& CameraMotion::settings() const noexcept {
    return settings_;
}

float CameraMotion::clamp(float value, float low, float high) noexcept {
    return std::max(low, std::min(value, high));
}

float CameraMotion::smoothStep(float value) noexcept {
    const float x = clamp(value, 0.0F, 1.0F);
    return x * x * (3.0F - 2.0F * x);
}

void CameraMotion::spring(Axis& axis, float target, float dt, float response_seconds) noexcept {
    // Critically damped spring: stable, smooth settling without oscillatory overshoot.
    const float tau = std::max(0.025F, response_seconds);
    const float omega = 2.0F / tau;
    const float acceleration = (target - axis.position) * omega * omega
                             - 2.0F * omega * axis.velocity;
    axis.velocity += acceleration * dt;
    axis.position += axis.velocity * dt;
}

CameraOffset CameraMotion::update(const TelemetrySample& sample, float delta_seconds) {
    if (!settings_.enabled) {
        reset();
        return {};
    }

    const float dt = clamp(delta_seconds, 0.001F, kMaxDeltaSeconds);
    const float strength = clamp(settings_.overall_strength, 0.0F, 2.0F);
    const float longitudinal_g = clamp(sample.longitudinal_accel / kGravity, -1.5F, 1.5F);
    const float lateral_g = clamp(sample.lateral_accel / kGravity, -1.5F, 1.5F);
    const float vertical_g = clamp(sample.vertical_accel / kGravity, -3.0F, 3.0F);

    // Inertia: acceleration pushes the head opposite the truck's acceleration.
    const float target_pitch = clamp(-longitudinal_g * settings_.acceleration_pitch_deg_per_g,
                                     -settings_.max_pitch_deg, settings_.max_pitch_deg);
    const float target_roll = clamp(-lateral_g * settings_.corner_roll_deg_per_g,
                                    -settings_.max_roll_deg, settings_.max_roll_deg);
    const float target_yaw = clamp(-sample.yaw_rate * settings_.corner_counter_yaw_deg_per_rad_s,
                                   -settings_.max_yaw_deg, settings_.max_yaw_deg);

    // Ignore gentle suspension noise; respond only to meaningful vertical events.
    const float bump = std::copysign(smoothStep((std::abs(vertical_g) - 0.12F) / 1.6F),
                                     vertical_g);
    const float target_bump_pitch = clamp(-bump * settings_.bump_pitch_deg_per_g,
                                          -0.5F, 0.5F);
    const float target_vertical = clamp(-bump * settings_.bump_vertical_m_per_g,
                                        -settings_.max_vertical_m, settings_.max_vertical_m);

    // A very small engine idle tremor fades as road speed increases.
    const float idle_factor = 1.0F - smoothStep(sample.speed_mps / 4.0F);
    const float rpm_factor = clamp(sample.engine_rpm / 900.0F, 0.0F, 1.5F);
    vibration_phase_ += dt * (5.0F + clamp(sample.engine_rpm, 0.0F, 3000.0F) * 0.012F);
    if (vibration_phase_ > 2.0F * kPi) {
        vibration_phase_ = std::fmod(vibration_phase_, 2.0F * kPi);
    }
    const float vibration = std::sin(vibration_phase_) * settings_.idle_vibration_deg
                          * idle_factor * rpm_factor;

    const float response = clamp(settings_.smoothing_seconds, 0.04F, 1.0F);
    spring(pitch_, (target_pitch + target_bump_pitch + vibration) * strength, dt, response);
    spring(roll_, target_roll * strength, dt, response * 1.15F);
    spring(yaw_, target_yaw * strength, dt, response * 1.25F);
    spring(vertical_, target_vertical * strength, dt, response * 0.8F);

    CameraOffset result;
    result.yaw_deg = clamp(yaw_.position, -settings_.max_yaw_deg, settings_.max_yaw_deg);
    result.pitch_deg = clamp(pitch_.position, -settings_.max_pitch_deg, settings_.max_pitch_deg);
    result.roll_deg = clamp(roll_.position, -settings_.max_roll_deg, settings_.max_roll_deg);
    result.vertical_m = clamp(vertical_.position, -settings_.max_vertical_m,
                               settings_.max_vertical_m);
    return result;
}

void CameraMotion::reset() noexcept {
    yaw_ = {};
    pitch_ = {};
    roll_ = {};
    vertical_ = {};
    vibration_phase_ = 0.0F;
}

} // namespace realife
