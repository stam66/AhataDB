"""Bounded adult outpatient profiles; no clinical attributes derive from identity."""

import json
import tomllib
from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path

from ahatadb.config import ConfigurationError, CoreConfig


@dataclass(frozen=True, slots=True)
class HealthConfig:
    patients: int
    clinicians: int
    facilities: int
    encounters: int
    appointments: int
    history_days: int = 730

    def __post_init__(self):
        for name, value in asdict(self).items():
            if type(value) is not int or not 0 <= value < 1_000_000_000:
                raise ConfigurationError(f"Health {name} must be an integer in 0..999999999")
        if not 400 <= self.history_days <= 3650:
            raise ConfigurationError("Health history_days must be in 400..3650")
        if self.encounters > 2 * self.patients:
            raise ConfigurationError("Health supports at most two encounters per patient")
        if self.appointments < self.encounters:
            raise ConfigurationError("Health appointments cannot be fewer than encounters")
        if self.appointments and not (self.patients and self.clinicians and self.facilities):
            raise ConfigurationError(
                "Health appointments require patients, clinicians and facilities"
            )

    def validate_core(self, core: CoreConfig):
        if self.patients + self.clinicians > core.people:
            raise ConfigurationError("Health disjoint patient/clinician roles exceed Core people")
        if self.facilities > core.locations:
            raise ConfigurationError("Health facilities exceed Core locations")

    def canonical_json(self):
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))


def load_health_config(profile="tiny", *, path: Path | None = None, **overrides) -> HealthConfig:
    if path is None:
        if profile not in {"tiny", "small", "medium"}:
            raise ConfigurationError(f"unknown Health profile: {profile}")
        text = files("ahatadb.profiles").joinpath(f"health-{profile}.toml").read_text("utf-8")
    else:
        text = path.read_text("utf-8")
    try:
        values = tomllib.loads(text)
        values.update({k: v for k, v in overrides.items() if v is not None})
        return HealthConfig(**values)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"invalid Health configuration: {exc}") from exc
