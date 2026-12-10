# LuminDelta

*Compare with context.*

LuminDelta is a Python project for comparing absolute luminance measurements of the same SDR display. Its Python API loads and validates a single recorded session.

## Load a session

Use Python 3.12 and run these commands from the repository root. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uv sync --locked
uv run --locked --offline python - <<'PY'
from lumindelta import load_session

session = load_session("examples/synthetic/session")
for reading in session.readings:
    print(reading.order, reading.patch_id, reading.xyz[1])
PY
```

The example prints acquisition order, patch identifier and Y in cd/m². Its invented readings include a recorded zero at black and two measurements at mid-grey. The manifest declares a high-grey patch that has no reading.

Pass the directory containing `session.json` and `measurements.csv` to `load_session`. The returned session includes the manifest, individual XYZ readings in acquisition order and SHA-256 fingerprints of both input files. Catch `lumindelta.InputError` to report rejected input. A CSV row diagnostic identifies its first physical line. [Session format](docs/formats.md) [Measurement method](docs/method.md)

## Run the offline checks

```sh
uv sync --locked
uv run --locked --offline python -m pytest
uv run --locked --offline ruff check .
uv run --locked --offline ruff format --check .
uv run --locked --offline ty check
```

The GitHub Actions workflow runs the same checks on pull requests and pushes to `main`. The tests use local synthetic data.
