"""Strict, explicit generation inputs. Loading a profile never uses the clock."""

import json
import tomllib
from dataclasses import asdict, dataclass
from datetime import date
from importlib.resources import files
from pathlib import Path

from faker.config import AVAILABLE_LOCALES


class ConfigurationError(ValueError):
    """The requested source dataset is invalid or infeasible."""


@dataclass(frozen=True, slots=True)
class CoreConfig:
    seed: int
    as_of_date: date
    people: int
    organisations: int
    employees: int
    departments: int
    locations: int
    locale_weights: tuple[tuple[str, int], ...]

    def __post_init__(self):
        for name in ("seed", "people", "organisations", "employees", "departments", "locations"):
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= 2**63 - 1:
                raise ConfigurationError(f"{name} must be a nonnegative signed 64-bit integer")
        if not isinstance(self.as_of_date, date) or type(self.as_of_date) is not date:
            raise ConfigurationError("as_of_date must be a calendar date")
        if self.as_of_date.year < 1900:
            raise ConfigurationError("as_of_date must be in or after 1900")
        if any(
            getattr(self, name) >= 1_000_000_000
            for name in ("people", "organisations", "employees", "departments", "locations")
        ):
            raise ConfigurationError("entity counts must be below the 1-billion ID block")
        if self.organisations < 1:
            raise ConfigurationError("at least one organisation is required")
        if self.employees > self.people:
            raise ConfigurationError("employees cannot exceed people in this generator")
        if self.departments < self.organisations or self.locations < self.organisations:
            raise ConfigurationError(
                "each organisation requires at least one department and location"
            )
        if not self.locale_weights:
            raise ConfigurationError("locale_weights must not be empty")
        if len({k for k, _ in self.locale_weights}) != len(self.locale_weights):
            raise ConfigurationError("locale_weights contains duplicate locales")
        for locale, weight in self.locale_weights:
            if locale not in AVAILABLE_LOCALES:
                raise ConfigurationError(f"unsupported Faker locale: {locale}")
            if type(weight) is not int or weight <= 0:
                raise ConfigurationError(f"locale weight must be a positive integer: {locale}")
        object.__setattr__(self, "locale_weights", tuple(sorted(self.locale_weights)))

    def canonical_json(self) -> str:
        values = asdict(self)
        values["as_of_date"] = self.as_of_date.isoformat()
        values["locale_weights"] = dict(self.locale_weights)
        return json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load_config(profile: str = "tiny", *, path: Path | None = None, **overrides) -> CoreConfig:
    if path is None:
        if profile not in {"tiny", "small", "medium"}:
            raise ConfigurationError(f"unknown bundled profile: {profile}")
        text = files("ahatadb.profiles").joinpath(f"{profile}.toml").read_text("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    try:
        values = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(f"invalid TOML: {exc}") from exc
    values.update({k: v for k, v in overrides.items() if v is not None})
    expected = set(CoreConfig.__dataclass_fields__)
    if set(values) != expected:
        raise ConfigurationError(
            f"configuration keys: missing={sorted(expected - set(values))}, "
            f"unknown={sorted(set(values) - expected)}"
        )
    try:
        raw_date = values["as_of_date"]
        if not isinstance(raw_date, str) or date.fromisoformat(raw_date).isoformat() != raw_date:
            raise ValueError("expected YYYY-MM-DD text")
        values["as_of_date"] = date.fromisoformat(raw_date)
        if not isinstance(values["locale_weights"], dict):
            raise ValueError("locale_weights must be a table")
        values["locale_weights"] = tuple(sorted(values["locale_weights"].items()))
        return CoreConfig(**values)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(str(exc)) from exc
