# ATS Realistic Driver Camera

A standalone American Truck Simulator camera-effects project.

## Goal

Create a natural, in-cabin driver camera that simulates real head movement without a webcam, VR headset, or external tracker.

## Planned effects

- Acceleration and braking inertia
- Cornering lean and lateral movement
- Suspension response to bumps and road surfaces
- Subtle engine-idle vibration
- Steering-linked camera movement
- Smooth spring-damper return and configurable intensity
- Mouse look remains available

## Design constraints

- No webcam, VR, or head-tracking hardware.
- Motion must be driven by ATS telemetry wherever possible.
- Effects must be subtle, independently adjustable, and safe to disable.
- Do not bundle or copy third-party project code without respecting its license.

## Development status

Project scaffold only. No game plugin or compiled binary exists yet.

## Planned structure

- `docs/` — architecture, research, and implementation notes
- `src/` — plugin source
- `tests/` — math and telemetry tests
- `third_party/` — documented SDK dependencies (not vendored unless permitted)
