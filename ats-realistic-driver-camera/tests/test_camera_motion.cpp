#include "core/CameraMotion.hpp"

#include <cassert>
#include <cmath>
#include <iostream>

namespace {
bool near(float a, float b, float epsilon = 1.0e-5F) {
    return std::abs(a - b) <= epsilon;
}
}

int main() {
    using namespace realife;

    CameraMotion camera;
    TelemetrySample idle{};
    idle.engine_rpm = 650.0F;

    const CameraOffset idle_frame = camera.update(idle, 1.0F / 60.0F);
    assert(std::isfinite(idle_frame.pitch_deg));
    assert(std::isfinite(idle_frame.roll_deg));

    TelemetrySample braking{};
    braking.longitudinal_accel = -4.0F;
    CameraOffset braking_frame{};
    for (int i = 0; i < 90; ++i) {
        braking_frame = camera.update(braking, 1.0F / 60.0F);
    }
    assert(braking_frame.pitch_deg > 0.0F);

    camera.reset();
    TelemetrySample right_turn{};
    right_turn.lateral_accel = 3.0F;
    CameraOffset turn_frame{};
    for (int i = 0; i < 90; ++i) {
        turn_frame = camera.update(right_turn, 1.0F / 60.0F);
    }
    assert(turn_frame.roll_deg < 0.0F);

    MotionSettings disabled{};
    disabled.enabled = false;
    camera.setSettings(disabled);
    const CameraOffset off = camera.update(braking, 1.0F / 60.0F);
    assert(near(off.yaw_deg, 0.0F));
    assert(near(off.pitch_deg, 0.0F));
    assert(near(off.roll_deg, 0.0F));
    assert(near(off.vertical_m, 0.0F));

    camera.setSettings(MotionSettings{});
    TelemetrySample extreme{};
    extreme.longitudinal_accel = -1000.0F;
    extreme.lateral_accel = 1000.0F;
    extreme.vertical_accel = 1000.0F;
    extreme.yaw_rate = 1000.0F;
    for (int i = 0; i < 300; ++i) {
        const auto frame = camera.update(extreme, 1.0F / 60.0F);
        assert(std::abs(frame.pitch_deg) <= camera.settings().max_pitch_deg);
        assert(std::abs(frame.roll_deg) <= camera.settings().max_roll_deg);
        assert(std::abs(frame.yaw_deg) <= camera.settings().max_yaw_deg);
        assert(std::abs(frame.vertical_m) <= camera.settings().max_vertical_m);
    }

    std::cout << "Camera motion core tests passed\n";
    return 0;
}
