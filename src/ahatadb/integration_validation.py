"""Bridge references, safety, roles, coverage and association chronology."""

import json
import re
from collections import Counter
from datetime import date

from ahatadb.distributions import SCHEMA_PATHS
from ahatadb.model.integration import MODULE_TABLES, POLICIES
from ahatadb.resources import canonical_json, resource_text, sha256
from ahatadb.validation import ValidationError, config_from_json


def validate_integration_rows(tables, as_of_date):
    errors = []
    assets = {r["asset_id"]: r for r in tables.get("media_asset", [])}
    provenance = {r["asset_id"]: r for r in tables.get("media_provenance", [])}
    for specs in MODULE_TABLES.values():
        for spec in specs:
            if spec.name not in tables:
                continue
            parent, key, kind, role, caption = POLICIES[spec.name]
            parents = {r[key]: r for r in tables[parent]}
            seen, primaries = set(), set()
            for row in tables[spec.name]:
                if set(row) != set(spec.columns):
                    raise ValidationError([f"{spec.name}: column inventory"])
                for column in spec.schema()["columns"]:
                    value = row[column["name"]]
                    expected = int if column["type"] == "integer" else str
                    if type(value) is not expected or (expected is str and not value.strip()):
                        raise ValidationError([f"{spec.name}: invalid type or blank text"])
                    if expected is int and not 0 <= value < 2**63:
                        errors.append(f"{spec.name}: integer range")
                identity = tuple(row[k] for k in spec.primary_key)
                if identity in seen:
                    errors.append(f"{spec.name}: duplicate bridge key")
                seen.add(identity)
                if row[key] not in parents or row["asset_id"] not in assets:
                    errors.append(f"{spec.name}: missing endpoint")
                    continue
                asset = assets[row["asset_id"]]
                origin = provenance.get(row["asset_id"], {})
                if (
                    asset["asset_kind"] != kind
                    or asset["is_synthetic"] != 1
                    or asset["contains_identifiable_people"] != 0
                    or origin.get("source_kind") != "original"
                ):
                    errors.append(f"{spec.name}: requires safe original synthetic {kind}")
                if row["link_role"] != role or row["caption_text"] != caption:
                    errors.append(f"{spec.name}: unsupported role or misleading caption")
                if "is_primary" in row:
                    if row["is_primary"] not in (0, 1):
                        errors.append(f"{spec.name}: invalid primary flag")
                    if row["is_primary"]:
                        if row[key] in primaries:
                            errors.append(f"{spec.name}: duplicate primary link")
                        primaries.add(row[key])
                try:
                    linked = date.fromisoformat(row["linked_on"])
                    if (
                        linked.isoformat() != row["linked_on"]
                        or linked > as_of_date
                        or row["linked_on"] < asset["created_on"]
                    ):
                        errors.append(f"{spec.name}: association date outside asset timeline")
                    entity_date = (
                        parents[row[key]].get("registered_on")
                        or parents[row[key]].get("signed_at", "")[:10]
                    )
                    if entity_date and row["linked_on"] < entity_date:
                        errors.append(f"{spec.name}: association precedes endpoint")
                except ValueError:
                    errors.append(f"{spec.name}: invalid association calendar date")
    if errors:
        raise ValidationError(errors)


def validate_integration_source(snapshot):
    modules = json.loads(snapshot.modules_json)
    rows = snapshot.row_maps()
    day = config_from_json(snapshot.config_json).as_of_date
    validate_integration_rows(rows, day)
    for name, specs in MODULE_TABLES.items():
        if name not in modules:
            continue
        if not isinstance(modules[name], dict):
            raise ValidationError(["invalid integration module metadata"])
        expected = {
            "schema_version": "0.1.0",
            "policy_version": 1,
            "schema_sha256": sha256(resource_text("schema", SCHEMA_PATHS[name]).encode()),
            "generator_sha256": modules[name].get("generator_sha256"),
        }
        if (
            canonical_json(modules) != snapshot.modules_json
            or modules[name] != expected
            or type(modules[name].get("policy_version")) is not int
            or not isinstance(expected["generator_sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", expected["generator_sha256"]) is None
        ):
            raise ValidationError(["invalid integration module metadata"])
        for spec in specs:
            parent, key, kind, _, _ = POLICIES[spec.name]
            pool = [a for a in rows["media_asset"] if a["asset_kind"] == kind]
            counts = Counter(r[key] for r in rows[spec.name])
            for i, entity in enumerate(rows[parent]):
                expected_count = int(bool(pool))
                if parent == "retail_product" and pool and len(pool) > 1 and i % 7 == 0:
                    expected_count += 1
                if counts[entity[key]] != expected_count:
                    raise ValidationError([f"{spec.name}: source bridge coverage mismatch"])
            if "is_primary" in spec.columns:
                primary = Counter(r[key] for r in rows[spec.name] if r["is_primary"])
                if any(primary[e[key]] != int(bool(pool)) for e in rows[parent]):
                    raise ValidationError([f"{spec.name}: source primary coverage mismatch"])
