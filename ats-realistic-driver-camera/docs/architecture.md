# Architecture and ATS integration

## Current milestone: portable motion core

The first implementation deliberately has no dependency on ATS, SPF, Windows, or a camera SDK. It accepts a normalized telemetry sample and produces small additive camera offsets. This lets the motion math be tested deterministically before it can affect a live game camera.

## Planned runtime adapter

The reference implementation to study is [MotionCab](https://github.com/aefly/motioncab), a separate GPL-3.0 plugin. Its bundled `SPF_API/LICENSE` identifies the SPF API headers as Apache-2.0. We are not copying MotionCab source files; we are using the published API contract and independently implementing the motion model in this project.

The public SPF API surface documented in that project exposes:

- `SPF_TruckData.local_linear_acceleration` — truck-local acceleration (m/s²).
- `SPF_TruckData.local_angular_velocity` — truck-local angular velocity (rad/s).
- `SPF_TruckData.speed` — speed (m/s).
- `SPF_TruckData.engine_rpm` — engine RPM.
- `SPF_Telemetry_API.Tel_GetContext` and `Tel_RegisterForTruckData` — per-frame truck telemetry subscription.
- `SPF_Camera_API.Cam_GetCurrentCamera` — detect the active camera.
- `Cam_GetInteriorHeadRot` / `Cam_SetInteriorHeadRot` — read and write interior yaw/pitch. These angles are radians.
- `Cam_GetInteriorRollOffset` / `Cam_SetInteriorRollOffset` — additive interior roll offset in degrees.

Reference API headers and their license:
- [SPF telemetry data](https://github.com/aefly/motioncab/blob/main/SPF_API/SPF_TelemetryData.h)
- [SPF telemetry API](https://github.com/aefly/motioncab/blob/main/SPF_API/SPF_Telemetry_API.h)
- [SPF camera API](https://github.com/aefly/motioncab/blob/main/SPF_API/SPF_Camera_API.h)
- [SPF API license (Apache-2.0)](https://github.com/aefly/motioncab/blob/main/SPF_API/LICENSE)

## Integration rules

1. Only apply offsets while the interior camera is active.
2. Preserve the player's manual look: read the current yaw/pitch and add a small effect offset; never continuously overwrite the user's view with an absolute zero-based angle.
3. Use the additive roll API rather than replacing the game's base roll.
4. Restore all offsets to zero on disable, camera switch, world unload, or plugin shutdown.
5. Clamp delta time and all output channels. Never let a telemetry spike create a camera snap.
6. Keep the effect opt-in, independently adjustable, and initially subtle.

## Coordinate calibration still required

The exact sign and axis mapping of the truck-local acceleration vectors must be verified in-game with a controlled drive. The math core's normalized inputs use forward-positive longitudinal acceleration and right-positive lateral acceleration. The SPF adapter must map the actual ATS coordinate convention into that contract and validate it with a short telemetry recording.

## Not implemented yet

- SPF plugin manifest and lifecycle adapter.
- Live ATS telemetry subscription.
- Camera offset blending and safe restoration in-game.
- Settings UI and per-truck profiles.
- Build against the installed SPF Framework and in-game validation.
