"""Release regressions: malformed public input fails without a traceback or output."""

import json
from dataclasses import replace

import pytest

from ahatadb.cli import main
from ahatadb.model.snapshot import read_snapshot, write_snapshot
from ahatadb.resources import canonical_json
from ahatadb.validation import ValidationError, config_from_json


@pytest.mark.parametrize("root", [None, [], 1, "manifest", {}])
def test_snapshot_root_shape_rejected(tmp_path, root, capsys):
    (tmp_path / "manifest.json").write_text(json.dumps(root))
    output = tmp_path / "never.sqlite"
    assert main(["build", "--from-snapshot", str(tmp_path), "--output", str(output)]) == 2
    assert "invalid snapshot manifest structure" in capsys.readouterr().err
    assert not output.exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("identities", []),
        ("modules", []),
        ("modules", {"retail": []}),
        ("tables", {}),
        ("config_json", []),
        ("snapshot_version", 2.0),
    ],
)
def test_snapshot_manifest_field_shapes_rejected(snapshot, tmp_path, field, value):
    write_snapshot(snapshot, tmp_path / "source")
    path = tmp_path / "source/manifest.json"
    manifest = json.loads(path.read_text())
    manifest[field] = value
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="invalid snapshot manifest structure"):
        read_snapshot(path.parent)


@pytest.mark.parametrize("values", [None, [], {}, {"locale_weights": []}])
def test_source_configuration_shape_rejected(values):
    with pytest.raises(ValidationError, match="configuration structure"):
        config_from_json(canonical_json(values))


def test_source_configuration_locale_weights_shape_rejected(snapshot):
    values = json.loads(snapshot.config_json)
    values["locale_weights"] = []
    with pytest.raises(ValidationError, match="configuration structure"):
        config_from_json(canonical_json(values))
    broken = replace(snapshot, config_json=canonical_json(values))
    from ahatadb.validation import validate_source

    with pytest.raises(ValidationError, match="configuration structure"):
        validate_source(broken)
