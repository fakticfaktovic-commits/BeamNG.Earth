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
- Persistent SPF settings for enable/disable, overall strength, acceleration, cornering, smoothing, and engine vibration.
- Additive vertical suspension movement through the interior seat-position API.

## Build and test

See [docs/testing.md](docs/testing.md).

## ATS integration plan

The SPF adapter polls live truck telemetry and applies physics-driven yaw, pitch, additive roll, and a small vertical suspension offset while the interior camera is active. It removes its own previous-frame offsets before applying new ones, so manual mouse-look deltas and the user's seat position are preserved. SPF-managed settings allow disabling the effect and tuning overall strength, acceleration pitch, cornering roll/yaw, smoothing, and engine vibration.

See [architecture and API research](docs/architecture.md) and [SPF integration notes](docs/spf-integration.md).

## Constraints

- No webcam, VR, or head-tracking hardware.
- Motion is driven by ATS telemetry wherever possible.
- Effects must be subtle, independently adjustable, and safe to disable.
- The implementation is original; MotionCab is used only as a public API/reference project. Its source is GPL-3.0, while its bundled SPF API headers identify Apache-2.0 licensing.
- The plugin target and core tests are built by the Windows/Linux CI workflow. In-game behavior and the actual installed SPF runtime are not yet validated.
