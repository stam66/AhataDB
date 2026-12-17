"""Retail size profiles and feasibility checks against the shared Core source."""

import json
import tomllib
from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path

from ahatadb.config import ConfigurationError, CoreConfig


@dataclass(frozen=True, slots=True)
class RetailConfig:
    customers: int
    suppliers: int
    categories: int
    products: int
    warehouses: int
    orders: int
    order_window_days: int

    def __post_init__(self):
        for name, value in asdict(self).items():
            if type(value) is not int or not 0 <= value < 1_000_000_000:
                raise ConfigurationError(f"Retail {name} must be an integer in 0..999999999")
        if not 1 <= self.order_window_days <= 3650:
            raise ConfigurationError("order_window_days must be in 1..3650")
        if self.orders and not (self.customers and self.products and self.warehouses):
            raise ConfigurationError("orders require customers, products and warehouses")
        if self.products and not (self.categories and self.suppliers and self.warehouses):
            raise ConfigurationError("products require categories, suppliers and warehouses")

    def validate_core(self, core: CoreConfig):
        capacity = core.people + core.organisations - 1  # Exclude the Ahata Group root.
        if self.customers > capacity or self.suppliers > capacity:
            raise ConfigurationError(
                "Retail customers/suppliers exceed available non-root Core parties"
            )
        if self.warehouses > core.locations:
            raise ConfigurationError("Retail warehouses exceed Core locations")

    def canonical_json(self):
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))


def load_retail_config(profile="tiny", *, path: Path | None = None, **overrides) -> RetailConfig:
    if path is None:
        if profile not in {"tiny", "small", "medium"}:
            raise ConfigurationError(f"unknown Retail profile: {profile}")
        text = files("ahatadb.profiles").joinpath(f"retail-{profile}.toml").read_text("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    try:
        values = tomllib.loads(text)
        values.update({k: v for k, v in overrides.items() if v is not None})
        return RetailConfig(**values)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"invalid Retail configuration: {exc}") from exc
