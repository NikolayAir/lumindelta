# SDR measurement session format

## Manifest version 1

Supply every field in the table exactly once. Duplicate JSON members and unexpected or missing fields are input errors. Identifiers preserve case and allow 1–64 ASCII letters, digits, dots, underscores or hyphens, beginning with a letter or digit.

| Field | Accepted value |
| --- | --- |
| `schema_version` | Integer `1`. |
| `session_id` | Identifier for the acquisition session. |
| `data_kind` | `measured` for instrument data or `synthetic` for invented data. |
| `acquired_at` | UTC session start in `YYYY-MM-DDTHH:MM:SSZ` form, or `null` if unknown. |
| `provenance` | Dataset or original export, conversions, exclusions and any applicable citation or terms. Use `null` if unknown. |
| `observer` | `CIE 1931 2 degree`. |
| `xyz_scale` | `absolute`. |
| `y_unit` | `cd/m2`, for cd/m². All three XYZ components use the same scale. |
| `stimulus` | `SDR RGB8 full range`. |
| `conditions` | Object with all acquisition fields below. |
| `patches` | Object mapping 1–256 patch identifiers to distinct integer codes from 0 to 255. Code `c` denotes `R = G = B = c`. |

Use up to 500 printable characters without surrounding whitespace for text values. Use `null` for unknown conditions. A patch definition may remain in the manifest when there is no corresponding reading. [Synthetic manifest](../examples/synthetic/session/session.json)

| Condition | What to record |
| --- | --- |
| `display_id` | Identifier for the physical display. |
| `instrument_id` | Identifier for the measuring instrument. |
| `measurement_setup` | Procedure, timing, integration, instrument mode and correction, and geometry such as distance and aperture. |
| `signal_path` | Pattern generator and version, colour management, calibration LUT and other processing that affects the drive signal. |
| `patch_presentation` | Position, area, background, dwell and acquisition sequence or presentation protocol. |
| `display_preset` | Picture preset. |
| `brightness_setting` | Recorded display setting with its scale or units, for example `40%` on the display controls. |
| `adaptive_features` | `off`, `on` or `null` for features such as automatic brightness and dynamic contrast. |
| `ambient_light` | Ambient-light conditions at the display. |
| `warm_up` | Warm-up procedure and thermal conditions, where available. |
