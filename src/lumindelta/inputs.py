"""Load a session manifest and its recorded tristimulus readings."""

import csv
import hashlib
import io
import json
import re
from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass, fields
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Literal, cast, overload

MANIFEST_VERSION = 1
OBSERVER = "CIE 1931 2 degree"
Y_UNIT = "cd/m2"
STIMULUS = "SDR RGB8 full range"
MANIFEST_NAME = "session.json"
MEASUREMENTS_NAME = "measurements.csv"
CONDITIONS = (
    "display_id",
    "instrument_id",
    "measurement_setup",
    "signal_path",
    "patch_presentation",
    "display_preset",
    "brightness_setting",
    "adaptive_features",
    "ambient_light",
    "warm_up",
)
CSV_COLUMNS = ("measurement_id", "patch_id", "order", "X", "Y", "Z", "source_ref")

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_ORDER = re.compile(r"[1-9][0-9]{0,7}")
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.[0-9]{1,6})?")
_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")

type XYZ = tuple[Decimal, Decimal, Decimal]


class InputError(ValueError):
    """The supplied files do not meet the session input contract."""


@dataclass(frozen=True, slots=True, eq=False)
class SessionManifest(Mapping[str, object]):
    """Read-only metadata with mapping equality and typed field lookups."""

    schema_version: int
    session_id: str
    data_kind: Literal["measured", "synthetic"]
    acquired_at: str | None
    provenance: str | None
    observer: str
    xyz_scale: str
    y_unit: str
    stimulus: str
    conditions: Mapping[str, str | None]
    patches: Mapping[str, int]

    @overload
    def __getitem__(self, key: Literal["conditions"]) -> Mapping[str, str | None]: ...
    @overload
    def __getitem__(self, key: Literal["patches"]) -> Mapping[str, int]: ...
    @overload
    def __getitem__(self, key: Literal["schema_version"]) -> int: ...
    @overload
    def __getitem__(
        self, key: Literal["data_kind"]
    ) -> Literal["measured", "synthetic"]: ...
    @overload
    def __getitem__(self, key: Literal["acquired_at", "provenance"]) -> str | None: ...
    @overload
    def __getitem__(
        self, key: Literal["session_id", "observer", "xyz_scale", "y_unit", "stimulus"]
    ) -> str: ...
    @overload
    def __getitem__(self, key: str) -> object: ...

    def __getitem__(self, key: str) -> object:
        if key not in _MANIFEST_KEYS:
            raise KeyError(key)
        return getattr(self, key)

    def __iter__(self) -> Iterator[str]:
        return iter(_MANIFEST_KEYS)

    def __len__(self) -> int:
        return len(_MANIFEST_KEYS)


_MANIFEST_KEYS = tuple(field.name for field in fields(SessionManifest))


@dataclass(frozen=True)
class Reading:
    """One recorded XYZ observation and its source location."""

    measurement_id: str
    patch_id: str
    order: int
    xyz: XYZ
    csv_line: int
    source_ref: str | None


@dataclass(frozen=True)
class Session:
    """Validated manifest, acquisition-ordered readings and input fingerprints."""

    manifest: SessionManifest
    readings: tuple[Reading, ...]
    manifest_sha256: str
    measurements_sha256: str


def load_session(directory: str | Path) -> Session:
    """Load a session directory, raising InputError if either file is invalid."""
    root = Path(directory)
    manifest_path = root / MANIFEST_NAME
    table_path = root / MEASUREMENTS_NAME
    text, manifest_digest = _read_text(manifest_path, 64 * 1024)
    manifest = _read_manifest(text, manifest_path)
    text, table_digest = _read_text(table_path, 4 * 1024 * 1024)
    readings = _read_measurements(text, table_path, manifest["patches"])
    return Session(manifest, readings, manifest_digest, table_digest)


def _read_text(path: Path, limit: int) -> tuple[str, str]:
    try:
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
    except OSError as error:
        raise InputError(f"{path}: {error.strerror or error}") from error
    if len(raw) > limit:
        raise InputError(f"{path}: exceeds {limit:,} bytes")
    try:
        text = raw.decode("utf-8").removeprefix("\ufeff")
    except UnicodeDecodeError as error:
        raise InputError(
            f"{path}: invalid UTF-8 at byte offset {error.start}"
        ) from error
    return text, hashlib.sha256(raw).hexdigest()


def _unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON member {key!r}")
        result[key] = value
    return result


def _reject_constant(token: str) -> None:
    raise InputError(f"invalid JSON number {token}")


def _fields(
    value: object, expected: Collection[str], location: str
) -> dict[str, object]:
    if not isinstance(value, dict):
        raise InputError(f"{location} must be a JSON object")
    missing = set(expected) - value.keys()
    unexpected = value.keys() - set(expected)
    if missing or unexpected:
        raise InputError(
            f"{location} has missing fields {sorted(missing)!r} "
            f"and unexpected fields {sorted(unexpected)!r}"
        )
    return value


def _identifier(value: object, field: str) -> str:
    if isinstance(value, str) and _IDENTIFIER.fullmatch(value):
        return value
    raise InputError(
        f"{field} must be an identifier of 1–64 ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit"
    )


def _text_or_unknown(
    value: object, field: str, *, missing_description: str = "null"
) -> str | None:
    if value is None:
        return None
    if (
        isinstance(value, str)
        and 1 <= len(value) <= 500
        and value.isprintable()
        and value == value.strip()
    ):
        return value
    raise InputError(
        f"{field} must be {missing_description} or 1–500 printable characters without surrounding whitespace"
    )


def _timestamp(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str) and _TIMESTAMP.fullmatch(value):
        try:
            datetime.fromisoformat(value)
        except ValueError as error:
            raise InputError("acquired_at is not a valid UTC time") from error
        return value
    raise InputError(
        "acquired_at must be null or a UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)"
    )


def _patches(value: object) -> dict[str, int]:
    if not isinstance(value, dict) or not 1 <= len(value) <= 256:
        raise InputError("patches must contain 1–256 patch definitions")
    definitions: dict[str, int] = {}
    codes: set[int] = set()
    for key, code in value.items():
        name = _identifier(key, "patch ID")
        if type(code) is not int or not 0 <= code <= 255:
            raise InputError(
                f"patch {name!r} must have an integer neutral drive code from 0 to 255"
            )
        if code in codes:
            raise InputError(
                f"ambiguous patch definitions for neutral drive code {code}"
            )
        definitions[name] = code
        codes.add(code)
    return definitions


def _read_manifest(text: str, path: Path) -> SessionManifest:
    try:
        fields = _fields(
            json.loads(
                text, object_pairs_hook=_unique_members, parse_constant=_reject_constant
            ),
            _MANIFEST_KEYS,
            "manifest",
        )
        version = fields["schema_version"]
        if type(version) is not int or version != MANIFEST_VERSION:
            raise InputError(f"schema_version must be {MANIFEST_VERSION}")
        data_kind = fields["data_kind"]
        if data_kind not in ("measured", "synthetic"):
            raise InputError("data_kind must be 'measured' or 'synthetic'")
        for key, supported in (
            ("observer", OBSERVER),
            ("xyz_scale", "absolute"),
            ("y_unit", Y_UNIT),
            ("stimulus", STIMULUS),
        ):
            if fields[key] != supported:
                raise InputError(f"{key} must be {supported!r}")
        conditions = {
            key: _text_or_unknown(value, f"conditions.{key}")
            for key, value in _fields(
                fields["conditions"], CONDITIONS, "conditions"
            ).items()
        }
        if conditions["adaptive_features"] not in (None, "off", "on"):
            raise InputError("conditions.adaptive_features must be null, 'off' or 'on'")
        return SessionManifest(
            schema_version=MANIFEST_VERSION,
            session_id=_identifier(fields["session_id"], "session_id"),
            data_kind=cast(Literal["measured", "synthetic"], data_kind),
            acquired_at=_timestamp(fields["acquired_at"]),
            provenance=_text_or_unknown(fields["provenance"], "provenance"),
            observer=OBSERVER,
            xyz_scale="absolute",
            y_unit=Y_UNIT,
            stimulus=STIMULUS,
            conditions=MappingProxyType(conditions),
            patches=MappingProxyType(_patches(fields["patches"])),
        )
    except (ValueError, RecursionError) as error:
        raise InputError(f"{path}: {error}") from error


def _component(value: str, name: str) -> Decimal:
    if _DECIMAL.fullmatch(value):
        return Decimal(value)
    raise InputError(
        f"{name} must be a decimal from 0 to 999999.999999 with up to six fractional digits"
    )


def _read_measurements(
    text: str, path: Path, patches: Mapping[str, int]
) -> tuple[Reading, ...]:
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    readings: list[Reading] = []
    identifiers: set[str] = set()
    orders: set[int] = set()
    line = 1
    try:
        if next(reader, None) != list(CSV_COLUMNS):
            raise InputError(f"expected CSV header {','.join(CSV_COLUMNS)}")
        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if len(readings) >= 20_000:
                raise InputError("exceeds 20,000 measurement rows")
            if len(row) != len(CSV_COLUMNS):
                raise InputError(f"expected {len(CSV_COLUMNS)} CSV fields")
            measurement_id, patch_id, order_text, x, y, z, source_ref = row
            _identifier(measurement_id, "measurement_id")
            if measurement_id in identifiers:
                raise InputError(f"duplicate measurement_id {measurement_id!r}")
            if patch_id not in patches:
                raise InputError(f"patch_id {patch_id!r} has no manifest definition")
            if not _ORDER.fullmatch(order_text):
                raise InputError(
                    "order must be a positive integer of at most eight digits"
                )
            order = int(order_text)
            if order in orders:
                raise InputError(f"duplicate acquisition order {order}")
            readings.append(
                Reading(
                    measurement_id=measurement_id,
                    patch_id=patch_id,
                    order=order,
                    xyz=(_component(x, "X"), _component(y, "Y"), _component(z, "Z")),
                    csv_line=line,
                    source_ref=_text_or_unknown(
                        source_ref or None, "source_ref", missing_description="empty"
                    ),
                )
            )
            identifiers.add(measurement_id)
            orders.add(order)
        if not readings:
            raise InputError("requires at least one measurement row")
    except (csv.Error, InputError) as error:
        raise InputError(f"{path}:{line}: {error}") from error
    return tuple(sorted(readings, key=lambda reading: reading.order))
