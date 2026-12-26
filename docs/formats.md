# SDR measurement session format

## Session directory

Place two files in the same directory. The session manifest (`session.json`) records the test setup and defines the patches. The measurements table (`measurements.csv`) contains the individual readings. Each reading refers to its patch through `patch_id`. Repeated readings share a patch identifier and keep their own measurement identifiers and acquisition order values.

The loader reads UTF-8 with an optional initial byte order mark. The manifest is limited to 64 KiB. The CSV is limited to 4 MiB and 20,000 readings. The SHA-256 fingerprints cover the original bytes, including any byte order mark and line endings.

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

Use 1–500 printable characters without surrounding whitespace for known text values. Use `null` for unknown conditions. A patch definition may remain in the manifest when there is no corresponding reading, as with `high-grey` in the [synthetic session manifest](../examples/synthetic/session/session.json).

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

The excerpt from the [synthetic CSV](../examples/synthetic/session/measurements.csv) shows a quoted source reference containing a comma.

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

Use only readings suitable for the acquisition. Record instrument flags or excluded readings with the original export and its preparation method. A rejected row diagnostic points to its first physical CSV line, counting the header as line 1.

## Loaded session

`lumindelta.load_session()` returns a validated `Session` with a read-only manifest and a tuple of individual readings sorted by acquisition order. Each reading contains its measurement identifier, patch identifier, acquisition order, XYZ as three `Decimal` values, the first physical CSV line of the record and an optional source reference.

For a `reading` in `session.readings`, use `session.manifest["patches"][reading.patch_id]` to look up its neutral RGB code. The `session.manifest["conditions"]` mapping holds the recorded setup, and `reading.csv_line` locates the record in the input CSV.

A reading with Y = 0 records a luminance of 0 cd/m². A declared patch without a measurement has no entry in the readings tuple.

### Read-only metadata

The manifest, acquisition conditions and patch definitions are read-only mappings. This prevents accidental edits to the recorded display identifier or RGB code associated with a reading after validation.

You can look up fields and iterate over the mappings. Item assignment and deletion raise `TypeError`. Unknown acquisition conditions remain `None`.

To correct a session, edit a copy of the input files and call `load_session()` on that directory. The call returns a separate session. The earlier session retains its original values and fingerprints.

### Copying and serialisation

The manifest supports the mapping interface. Calling `session.manifest.copy()` raises `AttributeError`. Use `dict(session.manifest["patches"])` for an editable copy of the patch definitions alone.

`json.dumps(session.manifest)` raises `TypeError`. A shallow copy with `dict(session.manifest)` still contains the nested read-only mappings, so `json.dumps(dict(session.manifest))` raises `TypeError` as well.

To make a separate JSON-serialisable copy of the manifest, convert the outer mapping and both nested mappings to ordinary dictionaries.

```python
import json

manifest = dict(session.manifest)
manifest["conditions"] = dict(session.manifest["conditions"])
manifest["patches"] = dict(session.manifest["patches"])
payload = json.dumps(manifest)
```

The example serialises only the manifest copy. The loaded `Session` keeps its read-only mappings. These mappings cause `copy.deepcopy(session.manifest)`, `copy.deepcopy(session)`, `pickle.dumps(session)` and `dataclasses.asdict(session)` to raise `TypeError`.

### Source records and diagnostics

`manifest_sha256` and `measurements_sha256` are the SHA-256 fingerprints of the bytes read from `session.json` and `measurements.csv`, respectively. Serialising the same manifest values again can produce different bytes and a different fingerprint. The stored fingerprints describe the bytes read at load time.

The loader opens the input files for reading and raises `lumindelta.InputError` for rejected input. Diagnostics identify the affected file and, for rejected CSV records, the first physical line of the record. Keep the original exports so you can follow any supplied source references. The [measurement guide](method.md#acquisition-context-and-source-records) describes the acquisition details to record.
