# SPF Framework integration

The first adapter targets the public SPF plugin ABI. The API headers and their
Apache-2.0 license are vendored under `third_party/spf_api`; see its
`NOTICE.md`.

## Current adapter behavior

- Exposes `SPF_GetPlugin` and `SPF_GetManifestAPI`.
- Acquires the plugin telemetry context on activation.
- Polls the current truck snapshot during SPF's per-frame `OnUpdate`.
- Maps SCS local axes (X right, Y up, Z forward) into the portable motion model.
- Applies yaw/pitch additively while preserving mouse-look changes between frames.
- Uses SPF's additive interior roll offset, preserving any pre-existing offset.
- Removes the last applied offsets when leaving the interior camera, unloading the
  game world, or unloading the plugin.

## User settings

The plugin registers an SPF-managed settings page. The following values are stored in the plugin's `settings.json`:

| Setting | Default | Range |
|---|---:|---:|
| `enabled` | `true` | on/off |
| `overall_strength` | `1.0` | 0–2 |
| `acceleration_pitch` | `1.15` | 0–4 |
| `corner_roll` | `1.8` | 0–5 |
| `corner_yaw` | `0.35` | 0–1.5 |
| `smoothing` | `0.18` s | 0.05–0.8 s |
| `engine_vibration` | `0.035`° | 0–0.15° |

Settings are re-read when SPF reports a setting change. The vertical suspension offset is currently derived from the motion model and follows the overall strength setting.

## Important validation limits

The adapter is an initial ABI integration, not yet validated inside ATS. The
sign of the local acceleration axes, the camera getter/setter interaction with
mouse look, and the behavior of the SPF runtime must be checked in a live game.
The adapter deliberately does not modify seat position or absolute camera roll.

Build the plugin with CMake using the bundled SPF API headers. Install the
resulting shared library in the SPF Framework plugin directory according to
that framework's installation instructions.
