# ATS Realistic Driver Camera

A standalone American Truck Simulator camera-effects project.

## Goal

Create a natural, in-cabin driver camera that simulates real head movement without a webcam, VR headset, or external tracker.

## Implemented

- Portable C++17 motion core independent of the game SDK.
- Spring-damper smoothing for yaw, pitch, roll, and tiny vertical movement.
- Telemetry-driven braking/acceleration inertia and cornering lean.
- Bump response and subtle engine-idle vibration.
- Configurable strength, smoothing, and hard output limits.
- Deterministic unit-test executable.

## Build and test

See [docs/testing.md](docs/testing.md).

## ATS integration plan

The next milestone is an SPF Framework adapter that maps live ATS telemetry to the portable motion core and applies additive offsets only while the interior camera is active.

See [architecture and API research](docs/architecture.md).

## Constraints

- No webcam, VR, or head-tracking hardware.
- Motion is driven by ATS telemetry wherever possible.
- Effects must be subtle, independently adjustable, and safe to disable.
- The implementation is original; MotionCab is used only as a public API/reference project. Its source is GPL-3.0, while its bundled SPF API headers identify Apache-2.0 licensing.
- No compiled plugin or in-game validated build exists yet.
