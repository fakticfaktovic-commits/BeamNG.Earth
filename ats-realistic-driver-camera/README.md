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
- SPF Framework plugin adapter with additive camera offsets and mouse-look preservation.

## Build and test

See [docs/testing.md](docs/testing.md).

## ATS integration plan

The SPF adapter now polls live truck telemetry and applies physics-driven yaw, pitch, and additive roll while the interior camera is active. It removes its own previous-frame offsets before applying new ones, so manual mouse-look deltas remain intact.

See [architecture and API research](docs/architecture.md) and [SPF integration notes](docs/spf-integration.md).

## Constraints

- No webcam, VR, or head-tracking hardware.
- Motion is driven by ATS telemetry wherever possible.
- Effects must be subtle, independently adjustable, and safe to disable.
- The implementation is original; MotionCab is used only as a public API/reference project. Its source is GPL-3.0, while its bundled SPF API headers identify Apache-2.0 licensing.
- The plugin target is configured in CMake, but a successful build and in-game validation have not yet been confirmed.
