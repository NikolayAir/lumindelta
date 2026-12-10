"""Validate manifests for recorded SDR measurement sessions."""

import json
import re
from collections.abc import Collection
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict, cast

MANIFEST_VERSION = 1
OBSERVER = "CIE 1931 2 degree"
Y_UNIT = "cd/m2"
STIMULUS = "SDR RGB8 full range"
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

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


class InputError(ValueError):
    """The supplied files do not meet the session input contract."""


class SessionManifest(TypedDict):
    schema_version: int
    session_id: str
    data_kind: Literal["measured", "synthetic"]
    acquired_at: str | None
    provenance: str | None
    observer: str
    xyz_scale: str
    y_unit: str
    stimulus: str
    conditions: dict[str, str | None]
    patches: dict[str, int]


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


def _text_or_unknown(value: object, field: str) -> str | None:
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
        f"{field} must be null or 1–500 printable characters without surrounding whitespace"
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
            SessionManifest.__required_keys__,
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
            conditions=conditions,
            patches=_patches(fields["patches"]),
        )
    except (ValueError, RecursionError) as error:
        raise InputError(f"{path}: {error}") from error
