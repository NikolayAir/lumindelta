# LuminDelta

*Compare with context.*

LuminDelta is a Python tool for reviewing recorded display measurements. It loads a description of the test setup and a table of individual readings. If a reading looks unexpected, you can find its row in the input file and check the recorded display, instrument and intended test patch (the area defined for measurement).

The Python API loads and validates one standard dynamic range (SDR) session at a time. Luminance describes light from the display surface in the direction of measurement. The loader preserves absolute luminance in candelas per square metre (cd/m²).

Comparisons of sessions from the same physical display are planned. One use is reviewing measurements taken before and after a brightness setting change. Each reported difference will link back to the readings for the same RGB code.

## Load a session

[Install uv](https://docs.astral.sh/uv/getting-started/installation/) and use Python 3.12. Run the synthetic example from the repository root.

```sh
uv sync --locked
uv run --locked --offline python - <<'PY'
from lumindelta import load_session

session = load_session("examples/synthetic/session")
for reading in session.readings:
    print(reading.order, reading.patch_id, reading.xyz[1])
PY
```

The columns show acquisition order, patch identifier and luminance (Y) in cd/m². The loader sorts readings by the recorded order, which can differ from the row order in the CSV file.

```text
10 black 0
20 middle 39
30 middle 41.125000
40 white 100
```

The two `middle` readings record 39 and 41.125000 cd/m² for the same mid-grey patch (RGB 128, 128, 128). The black patch has a recorded value of 0 cd/m². The manifest declares `high-grey` (code 192), but no reading was recorded for it.

### Trace a reading

The third reading in the output is measurement `m-27`. Its `csv_line` identifies line 2 of [measurements.csv](examples/synthetic/session/measurements.csv). Use its `patch_id`, `middle`, to find RGB code 128 in the `patches` mapping in [session.json](examples/synthetic/session/session.json). The same manifest records the display (`demo-display-01`) and instrument (`demo-meter-01`). The reading's optional `source_ref` points to the fictional `demo archive, record 3`.

The session stores a SHA-256 fingerprint for each input file. A reviewer can recompute a fingerprint to check that a file matches the bytes the loader read. Keep the original instrument export to follow references to earlier records.

### Load your own data

Prepare both files using the [session format](docs/formats.md) and pass their directory to `load_session()`. The [measurement guide](docs/method.md) explains what to record about the display and test setup.

Catch `lumindelta.InputError` to report rejected input. For example, a reading with an undefined patch ID produces a diagnostic with the CSV filename and the line where the row starts.

## Run the offline checks

```sh
uv sync --locked
uv run --locked --offline python -m pytest
uv run --locked --offline ruff check .
uv run --locked --offline ruff format --check .
uv run --locked --offline ty check
```

The GitHub Actions workflow runs the same checks on pull requests and pushes to `main`. The tests use local synthetic data.
