"""Install a wheel in a fresh venv, then build/validate outside the checkout offline.

Prepare the runtime wheelhouse with pip download --require-hashes beforehand.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

from ahatadb.config import load_config
from ahatadb.generators.core import generate_core
from ahatadb.generators.health import generate_health
from ahatadb.generators.integration import generate_integration
from ahatadb.generators.media import generate_media
from ahatadb.generators.retail import generate_retail
from ahatadb.health_config import load_health_config
from ahatadb.media_config import load_media_config
from ahatadb.retail_config import load_retail_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    expected = generate_integration(
        generate_health(
            generate_media(
                generate_retail(generate_core(load_config()), load_retail_config()),
                load_media_config(),
            ),
            load_health_config(),
        )
    ).dataset_id
    with tempfile.TemporaryDirectory(prefix="ahatadb-wheel-") as directory:
        scratch = Path(directory)
        venv.EnvBuilder(with_pip=True).create(scratch / "venv")
        python = scratch / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        def run(arguments):
            return subprocess.run(
                [str(python), *arguments], cwd=scratch, check=True, capture_output=True, text=True
            ).stdout

        run(
            [
                "-m",
                "pip",
                "install",
                "--no-index",
                "--find-links",
                str(args.wheelhouse.resolve()),
                "--require-hashes",
                "-r",
                str(root / "requirements/runtime.txt"),
            ]
        )
        run(["-m", "pip", "install", "--no-index", "--no-deps", str(args.wheel.resolve())])
        offline_cli = """
import socket, sys
def blocked(*args, **kwargs): raise AssertionError('network forbidden in smoke test')
socket.socket.connect = blocked
socket.create_connection = blocked
from ahatadb.cli import main
raise SystemExit(main(sys.argv[1:]))
"""
        base = json.loads(run(["-I", "-c", offline_cli, "build", "--output", "base-core.sqlite"]))
        assert base["distribution"] == "AhataCore"
        base_health = json.loads(
            run(
                [
                    "-I",
                    "-c",
                    offline_cli,
                    "build",
                    "--module",
                    "health",
                    "--output",
                    "base-health.sqlite",
                ]
            )
        )
        assert base_health["distribution"] == "AhataHealth"
        assert base_health["row_counts"]["health_encounter"] == 24
        run(
            [
                "-m",
                "pip",
                "install",
                "--no-index",
                "--find-links",
                str(args.wheelhouse.resolve()),
                "--require-hashes",
                "-r",
                str(root / "requirements/media.txt"),
            ]
        )
        run(
            [
                "-I",
                "-c",
                offline_cli,
                "snapshot",
                "--module",
                "all",
                "--output",
                "source",
            ]
        )
        for module in ("core", "retail", "media", "health", "all", "lite"):
            output = module + ".sqlite"
            built = json.loads(
                run(
                    [
                        "-I",
                        "-c",
                        offline_cli,
                        "build",
                        "--module",
                        module,
                        "--from-snapshot",
                        "source",
                        "--output",
                        output,
                    ]
                )
            )
            validated = json.loads(run(["-I", "-c", offline_cli, "validate", output]))
            assert built["dataset_id"] == validated["dataset_id"] == expected
            assert validated["valid"]
        built_set = json.loads(
            run(
                [
                    "-I",
                    "-c",
                    offline_cli,
                    "build-set",
                    "--from-snapshot",
                    "source",
                    "--output",
                    "six-files",
                ]
            )
        )
        checked_set = json.loads(run(["-I", "-c", offline_cli, "validate-set", "six-files"]))
        assert built_set["dataset_id"] == checked_set["dataset_id"] == expected
        assert len(checked_set["distributions"]) == 6
        metadata = json.loads(
            run(
                [
                    "-I",
                    "-c",
                    offline_cli,
                    "build",
                    "--module",
                    "media",
                    "--from-snapshot",
                    "source",
                    "--without-blobs",
                    "--output",
                    "metadata.sqlite",
                ]
            )
        )
        assert metadata["dataset_id"] == expected and metadata["row_counts"]["media_blob"] == 0
        exported = json.loads(
            run(
                [
                    "-I",
                    "-c",
                    offline_cli,
                    "export-media",
                    "--from-snapshot",
                    "source",
                    "--output",
                    "exported-media",
                ]
            )
        )
        assert exported["dataset_id"] == expected
        print(
            json.dumps(
                {
                    "wheel_smoke": "passed",
                    "offline": True,
                    "dataset_id": expected,
                    "python": sys.version.split()[0],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
