# LuminDelta

*Compare with context.*

LuminDelta helps engineers inspect absolute luminance measurements from a standard dynamic range (SDR) display. A change in the test pattern or instrument can affect a reading even when the display settings stay the same. LuminDelta links each reading to the intended stimulus, recorded measurement conditions and source record.

The Python API loads and validates one session at a time. Comparing sessions from the same physical display is planned.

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

The third reading in the output is measurement `m-27` on line 2 of [measurements.csv](examples/synthetic/session/measurements.csv). Its `source_ref` points to the fictional `demo archive, record 3`. In [session.json](examples/synthetic/session/session.json), `patches` maps `middle` to code 128 and `conditions` identifies the display (`demo-display-01`) and instrument (`demo-meter-01`).

The session's SHA-256 fingerprints identify the exact bytes read from each input file. Keep the original instrument export to follow references to earlier records.

### Load your own data

Pass the directory containing `session.json` and `measurements.csv` to `load_session()`. Catch `lumindelta.InputError` to report rejected input. A CSV row diagnostic identifies its first physical line. See the [session format](docs/formats.md) for required fields and the [measurement guide](docs/method.md) for the conditions to record.

## Run the offline checks

```sh
uv sync --locked
uv run --locked --offline python -m pytest
uv run --locked --offline ruff check .
uv run --locked --offline ruff format --check .
uv run --locked --offline ty check
```

The GitHub Actions workflow runs the same checks on pull requests and pushes to `main`. The tests use local synthetic data.
