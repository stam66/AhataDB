"""Shared dependency closure and the six supported distribution projections."""

from dataclasses import dataclass

MODULE_ORDER = ("retail", "media", "health", "integration_retail_media", "integration_health_media")
DEPENDENCIES = {
    "retail": (),
    "media": (),
    "health": (),
    "integration_retail_media": ("retail", "media"),
    "integration_health_media": ("health", "media"),
}
SCHEMA_VERSIONS = {
    "core": "0.2.0",
    "retail": "0.1.0",
    "media": "0.2.0",
    "health": "0.1.0",
    "integration_retail_media": "0.1.0",
    "integration_health_media": "0.1.0",
}
SCHEMA_PATHS = {
    "core": "core.sql",
    "retail": "retail.sql",
    "media": "media.sql",
    "health": "health.sql",
    "integration_retail_media": "integration/retail_media.sql",
    "integration_health_media": "integration/health_media.sql",
}


@dataclass(frozen=True, slots=True)
class Distribution:
    name: str
    modules: tuple[str, ...]
    without_blobs: bool = False

    @property
    def filename(self):
        return self.name + ".sqlite"


DISTRIBUTIONS = {
    "all": Distribution("Ahata", MODULE_ORDER),
    "core": Distribution("AhataCore", ()),
    "retail": Distribution("AhataRetail", ("retail",)),
    "health": Distribution("AhataHealth", ("health",)),
    "media": Distribution("AhataMedia", ("media",)),
    "lite": Distribution("AhataLite", MODULE_ORDER, True),
}


def distribution_by_name(name):
    for distribution in DISTRIBUTIONS.values():
        if distribution.name == name:
            return distribution
    raise ValueError(f"unsupported distribution: {name}")
