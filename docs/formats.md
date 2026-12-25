# SDR measurement session format

## Session directory

Place `session.json` and `measurements.csv` in the same directory. The loader reads UTF-8 with an optional initial byte order mark. The manifest is limited to 64 KiB. The CSV is limited to 4 MiB and 20,000 readings. The SHA-256 fingerprints cover the original bytes, including any byte order mark and line endings.

## Manifest version 1

Supply every field in the table exactly once. Duplicate JSON members and unexpected or missing fields are input errors. Identifiers for sessions (`session_id`), patches (keys in `patches` and the CSV `patch_id`) and readings (`measurement_id`) preserve case. Each allows 1–64 ASCII letters, digits, dots, underscores or hyphens, beginning with a letter or digit.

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

Use 1–500 printable characters without surrounding whitespace for known text values. Use `null` for unknown conditions. A patch definition may remain in the manifest when there is no corresponding reading. [Synthetic manifest](../examples/synthetic/session/session.json)

The `display_id` and `instrument_id` fields follow the text rules and preserve the supplied characters and case. Use a consistent identifier for the individual physical unit across sessions, such as a serial number or laboratory asset ID. Include a unit-specific reference when recording a model name. Use `null` if the individual unit is unknown.

| Condition | What to record |
| --- | --- |
| `display_id` | Identifier for the individual physical display. |
| `instrument_id` | Identifier for the individual measuring instrument. |
| `measurement_setup` | Procedure, timing, integration, instrument mode and correction, and geometry such as distance and aperture. |
| `signal_path` | Pattern generator and version, colour management, calibration LUT and other processing that affects the drive signal. |
| `patch_presentation` | Position, area, background, dwell and acquisition sequence or presentation protocol. |
| `display_preset` | Picture preset. |
| `brightness_setting` | Recorded display setting with its scale or units, for example `40%` on the display controls. |
| `adaptive_features` | `off`, `on` or `null` for features such as automatic brightness and dynamic contrast. |
| `ambient_light` | Ambient-light conditions at the display. |
| `warm_up` | Warm-up procedure and thermal conditions, where available. |

## CSV readings

Supply the following header and at least one measurement row. Quote fields containing commas. Within a quoted field, represent a literal double quote by doubling it. A double quote after the first character in an unquoted `source_ref` is part of the value. Supply each field without surrounding whitespace.

```csv
measurement_id,patch_id,order,X,Y,Z,source_ref
m-27,middle,30,39,41.125000,44,"demo archive, record 3"
```

| Column | Meaning |
| --- | --- |
| `measurement_id` | Reading identifier, unique within the session. |
| `patch_id` | Identifier defined in the session manifest. Repeated readings use the same patch identifier and distinct measurement identifiers and order values. |
| `order` | Positive integer of up to eight digits without leading zeros. Each value is unique within the session. Gaps are allowed, and file order may differ from acquisition order. |
| `X`, `Y`, `Z` | Non-negative decimal strings up to `999999.999999`, with up to six fractional digits, no leading zeros apart from a single `0`, and no sign or exponent. These bounds describe the input format. |
| `source_ref` | Reference to the original record when prepared from another file. Leave it empty if unavailable. Use up to 500 printable characters without surrounding whitespace. |

Use only readings suitable for the acquisition. Record instrument flags or excluded readings with the original export and its preparation method. A rejected row diagnostic points to its first physical CSV line, counting the header as line 1. [Synthetic readings](../examples/synthetic/session/measurements.csv)

## Loaded session

`lumindelta.load_session` returns the validated manifest and a tuple of individual readings sorted by acquisition order. Each reading contains its identifier, patch identifier, order, XYZ as three `Decimal` values, first physical CSV line and optional source reference. `manifest_sha256` and `measurements_sha256` identify the input bytes. A measured luminance of zero is recorded as a reading with Y = 0. A declared patch without a measurement has no entry in the readings tuple.

The loaded `session.manifest`, `session.manifest["conditions"]` and `session.manifest["patches"]` are read-only mappings. You can look up fields and iterate over them. Item assignment and deletion raise `TypeError`. Unknown conditions remain `None`. Use `dict(session.manifest["patches"])` for a separate editable copy of the patch definitions. Copying the outer mapping alone leaves the nested mappings read-only. If you need a plain dictionary for JSON serialisation, copy the outer mapping and convert both nested mappings with `dict()`.

The nested read-only mappings also cause `copy.deepcopy(session.manifest)`, `pickle.dumps(session)` and `dataclasses.asdict(session)` to raise `TypeError`. Convert the manifest and both nested mappings to ordinary dictionaries when you need a separate serialisable manifest.

To correct a session, edit a copy of the input files and call `load_session` on that directory. The earlier session retains its original values and fingerprints.

The loader opens files for reading and raises `lumindelta.InputError` for rejected input. File-level diagnostics identify the file. CSV record diagnostics also carry a line number. Keep original exports to follow any supplied source references. [Measurement method](method.md)
