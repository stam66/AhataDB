"""Link existing original synthetic Media without changing sibling records or bytes."""

import json
from dataclasses import replace

from ahatadb.distributions import SCHEMA_PATHS
from ahatadb.model.integration import MODULE_TABLES, POLICIES
from ahatadb.model.snapshot import TableData
from ahatadb.resources import canonical_json, resource_text, sha256, source_identities
from ahatadb.validation import config_from_json, validate_source


def generate_integration(source):
    validate_source(source)
    modules = json.loads(source.modules_json)
    if any(name.startswith("integration_") for name in modules):
        raise ValueError("source already contains integration bridges")
    if "media" not in modules or not ({"retail", "health"} & set(modules)):
        raise ValueError("integration requires Media and Retail or Health")
    rows = source.row_maps()
    day = config_from_json(source.config_json).as_of_date.isoformat()
    assets = rows["media_asset"]
    added = []
    for module, specs in MODULE_TABLES.items():
        sibling = "retail" if module == "integration_retail_media" else "health"
        if sibling not in modules:
            continue
        modules[module] = {
            "schema_version": "0.1.0",
            "policy_version": 1,
            "schema_sha256": sha256(resource_text("schema", SCHEMA_PATHS[module]).encode()),
            "generator_sha256": dict(source_identities())["generator_sha256"],
        }
        for spec in specs:
            parent, key, kind, role, caption = POLICIES[spec.name]
            pool = [a["asset_id"] for a in assets if a["asset_kind"] == kind]
            records = []
            if pool:
                for i, entity in enumerate(rows[parent]):
                    values = (entity[key], pool[i % len(pool)], role)
                    if "is_primary" in spec.columns:
                        values += (1,)
                    records.append(spec.record_type(*values, caption, day))
                    if parent == "retail_product" and i % 7 == 0 and len(pool) > 1:
                        records.append(
                            spec.record_type(
                                entity[key], pool[(i + 1) % len(pool)], role, 0, caption, day
                            )
                        )
            records.sort(key=lambda r: tuple(getattr(r, k) for k in spec.primary_key))
            added.append(TableData(spec, tuple(records)))
    result = replace(
        source, tables=source.tables + tuple(added), modules_json=canonical_json(modules)
    )
    validate_source(result)
    return result
