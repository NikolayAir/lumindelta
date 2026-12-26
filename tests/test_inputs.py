import json
import re
import shutil
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any, assert_type

import pytest

from lumindelta import InputError, load_session

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "synthetic" / "session"


@pytest.fixture
def session_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "session"
    shutil.copytree(EXAMPLE, directory)
    return directory


def test_loads_readings_in_acquisition_order_with_source_evidence(
    session_directory: Path,
):
    manifest_path = session_directory / "session.json"
    table_path = session_directory / "measurements.csv"
    manifest_bytes = manifest_path.read_bytes()
    table_bytes = table_path.read_bytes()

    session = load_session(str(session_directory))

    assert session.manifest["schema_version"] == 1
    assert session.manifest["data_kind"] == "synthetic"
    assert session.manifest["observer"] == "CIE 1931 2 degree"
    assert session.manifest["xyz_scale"] == "absolute"
    assert session.manifest["y_unit"] == "cd/m2"
    assert session.manifest["stimulus"] == "SDR RGB8 full range"
    assert session.manifest["conditions"]["ambient_light"] is None
    assert session.manifest["conditions"]["warm_up"] is None
    assert session.manifest["conditions"]["brightness_setting"] == "40%"
    assert session.manifest["patches"] == {
        "black": 0,
        "middle": 128,
        "high-grey": 192,
        "white": 255,
    }

    assert [
        (item.measurement_id, item.patch_id, item.order, item.csv_line, item.source_ref)
        for item in session.readings
    ] == [
        ("m-09", "black", 10, 3, None),
        ("m-63", "middle", 20, 5, "demo middle"),
        ("m-27", "middle", 30, 2, "demo archive, record 3"),
        ("m-02", "white", 40, 4, "demo white"),
    ]
    assert [tuple(str(value) for value in item.xyz) for item in session.readings] == [
        ("0", "0", "0"),
        ("37", "39", "42"),
        ("39", "41.125000", "44"),
        ("95", "100", "108"),
    ]
    assert isinstance(session.readings[0].xyz[1], Decimal)
    assert session.manifest_sha256 == sha256(manifest_bytes).hexdigest()
    assert session.measurements_sha256 == sha256(table_bytes).hexdigest()
    assert manifest_path.read_bytes() == manifest_bytes
    assert table_path.read_bytes() == table_bytes


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        (None, "session_id", "other"),
        ("conditions", "display_id", "another-display"),
        ("patches", "middle", 255),
    ],
)
@pytest.mark.parametrize("operation", ["add", "replace", "delete"])
def test_rejected_edits_preserve_session_evidence(
    session_directory: Path,
    section: str | None,
    key: str,
    value: str | int,
    operation: str,
):
    raw = (session_directory / "session.json").read_bytes()
    csv = (session_directory / "measurements.csv").read_bytes()
    session = load_session(session_directory)
    other = load_session(session_directory)
    manifest = session.manifest
    # Exercise writes that static callers cannot make through Mapping.
    entries: Any = manifest if section is None else manifest[section]

    with pytest.raises(TypeError):
        if operation == "delete":
            del entries[key]
        elif operation == "add":
            entries["extra"] = value
        else:
            entries[key] = value

    assert session.manifest == json.loads(raw)
    assert session.manifest_sha256 == sha256(raw).hexdigest()
    assert session.measurements_sha256 == sha256(csv).hexdigest()
    assert session == other
    assert (session_directory / "session.json").read_bytes() == raw
    assert (session_directory / "measurements.csv").read_bytes() == csv


def test_reloading_corrected_inputs_keeps_the_first_session(session_directory: Path):
    path = session_directory / "session.json"
    original = path.read_bytes()
    first = load_session(session_directory)
    corrected = json.loads(original)
    corrected["conditions"]["display_id"] = "corrected-display"
    corrected["patches"]["middle"] = 127
    path.write_text(json.dumps(corrected), encoding="utf-8")
    second = load_session(session_directory)

    assert first.manifest == json.loads(original)
    assert second.manifest == corrected
    assert first.manifest_sha256 == sha256(original).hexdigest()
    assert second.manifest_sha256 == sha256(path.read_bytes()).hexdigest()
    assert first.manifest_sha256 != second.manifest_sha256
    assert first.measurements_sha256 == second.measurements_sha256
    assert first.readings == second.readings


def test_manifest_lookup_iteration_and_copies(session_directory: Path):
    session = load_session(session_directory)
    manifest = session.manifest
    expected = json.loads((session_directory / "session.json").read_bytes())
    assert_type(manifest["session_id"], str)
    assert_type(manifest["conditions"]["display_id"], str | None)
    assert_type(manifest["patches"]["middle"], int)
    assert dict(manifest) == expected
    assert dict(manifest["conditions"]) == expected["conditions"]
    assert dict(manifest["patches"]) == expected["patches"]
    with pytest.raises(KeyError):
        manifest["__class__"]

    shallow = dict(manifest)
    retained: Any = shallow["patches"]
    with pytest.raises(TypeError):
        retained["middle"] = 255
    patches = dict(manifest["patches"])
    patches["middle"] = 255
    assert manifest["patches"]["middle"] == 128
    assert manifest["conditions"]["ambient_light"] is None


def test_fingerprints_include_byte_order_mark_and_original_line_endings(
    session_directory: Path,
):
    original = load_session(session_directory)
    manifest_path = session_directory / "session.json"
    table_path = session_directory / "measurements.csv"
    manifest_bytes = (
        manifest_path.read_text(encoding="utf-8")
        .replace("\n", "\r\n")
        .encode("utf-8-sig")
    )
    table_bytes = (
        table_path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8-sig")
    )
    manifest_path.write_bytes(manifest_bytes)
    table_path.write_bytes(table_bytes)

    session = load_session(session_directory)

    assert session.manifest == original.manifest
    assert session.readings == original.readings
    assert [reading.csv_line for reading in session.readings] == [3, 5, 2, 4]
    assert session.manifest_sha256 == sha256(manifest_bytes).hexdigest()
    assert session.measurements_sha256 == sha256(table_bytes).hexdigest()
    assert session.manifest_sha256 != original.manifest_sha256
    assert session.measurements_sha256 != original.measurements_sha256


@pytest.mark.parametrize("field", ['meter"spot', '"meter""spot"'])
def test_preserves_double_quotes_in_source_refs(session_directory: Path, field: str):
    path = session_directory / "measurements.csv"
    path.write_bytes(path.read_bytes() + f"m-55,middle,50,37,39,42,{field}\n".encode())

    session = load_session(session_directory)

    assert session.readings[-1].source_ref == 'meter"spot'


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
        load_session(session_directory)


@pytest.mark.parametrize("field", ["display_id", "instrument_id"])
@pytest.mark.parametrize(
    "value",
    ["Lab A / Équipement #007", pytest.param("A" * 500, id="500-characters"), None],
)
def test_preserves_equipment_identifiers(
    session_directory: Path, field: str, value: str | None
):
    path = session_directory / "session.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["conditions"][field] = value
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    session = load_session(session_directory)

    assert session.manifest["conditions"][field] == value


@pytest.mark.parametrize("field", ["display_id", "instrument_id"])
@pytest.mark.parametrize(
    "value",
    ["", " Unit-1", "Unit-1\nrev2", pytest.param("A" * 501, id="501-characters"), 42],
)
def test_rejects_invalid_equipment_identifiers(
    session_directory: Path, field: str, value: object
):
    path = session_directory / "session.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["conditions"][field] = value
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(
        InputError, match=rf"session\.json: conditions\.{field} must be null"
    ):
        load_session(session_directory)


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
        load_session(session_directory)


@pytest.mark.parametrize(
    ("row", "diagnostic"),
    [
        ("m-63,middle,50,37,39,42,", "duplicate measurement_id 'm-63'"),
        ("m-55,middle,20,37,39,42,", "duplicate acquisition order 20"),
        ("m-55,unknown,50,37,39,42,", "patch_id 'unknown' has no manifest definition"),
        ("m-55,middle,0,37,39,42,", "order must be a positive integer"),
        ("m-55,middle,050,37,39,42,", "order must be a positive integer"),
        ("m-55,middle,50,37,-0.01,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,NaN,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,Infinity,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,1e2,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,1000000,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,1.0000001,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,,42,", "Y must be a decimal"),
        ("m-55,middle,50,37,39,42", "expected 7 CSV fields"),
        ('m-55,middle,50,37,39,42,"unterminated', "unexpected end of data"),
        (
            'm-55,middle,50,37,39,42,"one\ntwo"',
            "source_ref must be empty or 1–500 printable characters without surrounding whitespace",
        ),
    ],
)
def test_rejects_csv_rows_at_first_physical_line_without_changing_inputs(
    session_directory: Path, row: str, diagnostic: str
):
    manifest_path = session_directory / "session.json"
    table_path = session_directory / "measurements.csv"
    manifest_bytes = manifest_path.read_bytes()
    row_bytes = table_path.read_bytes() + (row + "\n").encode()
    table_path.write_bytes(row_bytes)

    with pytest.raises(
        InputError, match=rf"measurements\.csv:6:.*{re.escape(diagnostic)}"
    ):
        load_session(session_directory)

    assert manifest_path.read_bytes() == manifest_bytes
    assert table_path.read_bytes() == row_bytes


def test_missing_table_diagnostic_names_file(session_directory: Path):
    path = session_directory / "measurements.csv"
    path.unlink()

    with pytest.raises(InputError, match=rf"{re.escape(str(path))}:"):
        load_session(session_directory)


def test_rejects_wrong_csv_header_at_first_line(session_directory: Path):
    path = session_directory / "measurements.csv"
    path.write_bytes(path.read_bytes().replace(b",X,Y,Z,", b",Y,X,Z,", 1))

    with pytest.raises(InputError, match=r"measurements\.csv:1: expected CSV header"):
        load_session(session_directory)


def test_rejects_header_only_csv(session_directory: Path):
    path = session_directory / "measurements.csv"
    path.write_bytes(path.read_bytes().partition(b"\n")[0] + b"\n")

    with pytest.raises(
        InputError, match=r"measurements\.csv:2: requires at least one measurement row"
    ):
        load_session(session_directory)


@pytest.mark.parametrize("filename", ["session.json", "measurements.csv"])
def test_invalid_utf8_byte_offset_includes_bom(session_directory: Path, filename: str):
    (session_directory / filename).write_bytes(b"\xef\xbb\xbf{\xff}")

    with pytest.raises(
        InputError, match=rf"{re.escape(filename)}: invalid UTF-8 at byte offset 4"
    ):
        load_session(session_directory)


@pytest.mark.parametrize(
    ("filename", "limit"),
    [("session.json", 65_536), ("measurements.csv", 4_194_304)],
)
def test_applies_file_size_limits_before_parsing(
    session_directory: Path, filename: str, limit: int
):
    (session_directory / filename).write_bytes(b" " * (limit + 1))

    with pytest.raises(
        InputError, match=rf"{re.escape(filename)}: exceeds {limit:,} bytes"
    ):
        load_session(session_directory)


def test_rejects_first_reading_beyond_row_limit(session_directory: Path):
    path = session_directory / "measurements.csv"
    header = path.read_bytes().partition(b"\n")[0] + b"\n"
    rows = (f"r-{order},black,{order},0,0,0,\n" for order in range(1, 20_002))
    path.write_bytes(header + "".join(rows).encode())

    with pytest.raises(
        InputError, match=r"measurements\.csv:20002: exceeds 20,000 measurement rows"
    ):
        load_session(session_directory)
