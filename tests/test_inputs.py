import json
import re
import shutil
from pathlib import Path

import pytest

from lumindelta.inputs import InputError, _read_manifest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "synthetic" / "session"


@pytest.fixture
def session_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "session"
    shutil.copytree(EXAMPLE, directory)
    return directory


def test_loads_session_manifest(session_directory: Path):
    path = session_directory / "session.json"
    manifest = _read_manifest(path.read_text(encoding="utf-8"), path)

    assert manifest["schema_version"] == 1
    assert manifest["data_kind"] == "synthetic"
    assert manifest["observer"] == "CIE 1931 2 degree"
    assert manifest["xyz_scale"] == "absolute"
    assert manifest["y_unit"] == "cd/m2"
    assert manifest["stimulus"] == "SDR RGB8 full range"
    assert manifest["conditions"]["ambient_light"] is None
    assert manifest["conditions"]["warm_up"] is None
    assert manifest["conditions"]["brightness_setting"] == "40%"
    assert manifest["patches"] == {
        "black": 0,
        "middle": 128,
        "high-grey": 192,
        "white": 255,
    }


@pytest.mark.parametrize(
    ("field", "value", "diagnostic"),
    [
        ("schema_version", True, "schema_version must be 1"),
        ("schema_version", 2, "schema_version must be 1"),
        ("data_kind", "unknown", "data_kind must be"),
        ("observer", None, "observer must be 'CIE 1931 2 degree'"),
        ("observer", "CIE 1964 10 degree", "observer must be 'CIE 1931 2 degree'"),
        ("xyz_scale", "normalised", "xyz_scale must be 'absolute'"),
        ("y_unit", "relative", "y_unit must be 'cd/m2'"),
        ("stimulus", "HDR PQ", "stimulus must be 'SDR RGB8 full range'"),
        ("acquired_at", "2026-02-29T10:00:00Z", "acquired_at is not a valid UTC time"),
        ("acquired_at", "2026-01-15T10:00:00", "acquired_at must be"),
        (
            "conditions",
            {"display_id": "demo-display-01"},
            "conditions has missing fields",
        ),
        ("patches", {"grey": 128, "mid": 128}, "ambiguous patch definitions"),
        ("patches", {"white": 256}, "integer neutral drive code from 0 to 255"),
        ("patches", {"black": False}, "integer neutral drive code from 0 to 255"),
        ("patches", {}, "patches must contain 1–256 patch definitions"),
        ("unexpected_field", 1, "unexpected fields ['unexpected_field']"),
    ],
)
def test_rejects_invalid_manifest_fields(
    session_directory: Path, field: str, value: object, diagnostic: str
):
    path = session_directory / "session.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest[field] = value
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(InputError, match=rf"session\.json:.*{re.escape(diagnostic)}"):
        _read_manifest(path.read_text(encoding="utf-8"), path)


@pytest.mark.parametrize(
    ("replacement", "diagnostic"),
    [
        ('"black": 0, "black": 17', "duplicate JSON member 'black'"),
        ('"black": NaN', "invalid JSON number NaN"),
    ],
)
def test_rejects_ambiguous_or_nonstandard_manifest_json(
    session_directory: Path, replacement: str, diagnostic: str
):
    path = session_directory / "session.json"
    text = path.read_text(encoding="utf-8").replace('"black": 0', replacement)
    path.write_text(text, encoding="utf-8")

    with pytest.raises(InputError, match=rf"session\.json:.*{re.escape(diagnostic)}"):
        _read_manifest(path.read_text(encoding="utf-8"), path)
