"""Bounded, explicit synthetic media sizes."""

import json
import tomllib
from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path

from ahatadb.config import ConfigurationError


@dataclass(frozen=True, slots=True)
class MediaConfig:
    assets: int
    collections: int
    tags: int
    person_avatars: int = 0
    organisation_avatars: int = 0
    formal_portraits: int = 0
    casual_portraits: int = 0

    def __post_init__(self):
        for name, value in asdict(self).items():
            if type(value) is not int or not 0 <= value <= 10000:
                raise ConfigurationError(f"Media {name} must be an integer in 0..10000")
        people = self.person_avatars or self.formal_portraits
        if (self.assets or people or self.organisation_avatars) and (
            not self.collections or not self.tags
        ):
            raise ConfigurationError("Media assets require at least one collection and tag")
        if bool(self.formal_portraits) != bool(self.casual_portraits):
            raise ConfigurationError(
                "Media formal and casual portraits must both be zero or both be positive"
            )
        if self.person_avatars and self.formal_portraits:
            raise ConfigurationError("Media uses drawn person avatars or portraits, not both")
        if bool(people) != bool(self.organisation_avatars):
            raise ConfigurationError(
                "Media person pictures and organisation avatars must both be absent or both present"
            )

    def canonical_json(self):
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))


def load_media_config(profile="tiny", *, path: Path | None = None, **overrides):
    if path is None:
        if profile not in {"tiny", "small", "medium"}:
            raise ConfigurationError(f"unknown Media profile: {profile}")
        text = files("ahatadb.profiles").joinpath(f"media-{profile}.toml").read_text("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    try:
        values = tomllib.loads(text)
        values.update({k: v for k, v in overrides.items() if v is not None})
        return MediaConfig(**values)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"invalid Media configuration: {exc}") from exc
